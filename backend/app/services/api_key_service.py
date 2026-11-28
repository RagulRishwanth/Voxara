"""Per-User Encrypted API Key Management & Lightweight Provider Connection Testing.

- Strictly enforces per-user credential ownership (User A can never access User B's keys).
- Never returns decrypted keys via API responses and never logs keys.
- Tests Sarvam AI (`api-subscription-key`) and Google Gemini (preserving configured GEMINI_MODEL)
  using lightweight authenticated requests without running transcription or wasting credits.
"""

from __future__ import annotations

import logging
from typing import Optional

import requests
from google import genai
from google.genai import errors as genai_errors

from app.config.settings import get_settings
from app.database.user_settings_db import get_user_settings_db
from app.schemas.settings import (
    ApiKeyTestResponse,
    ApiKeysListResponse,
    ApiProvider,
    CustomProviderRole,
    CustomProviderStatus,
    CustomProviderTestResponse,
    ProviderApiKeyStatus,
)
from app.services.crypto_service import CryptoService, EncryptionConfigurationError
from app.services.custom_provider_service import (
    resolve_base_url_and_model,
    test_custom_provider_connection,
)
from app.utils.validation import utc_now_iso

logger = logging.getLogger(__name__)


class MissingUserApiKeyError(RuntimeError):
    """Raised when the authenticated user has not configured the required provider API key."""

    def __init__(self, provider: ApiProvider, message: Optional[str] = None) -> None:
        self.provider = provider
        if provider == "sarvam":
            default_msg = (
                "Sarvam AI API key is not configured for your account. "
                "Please open Settings → API Configuration to add and verify your Sarvam API key, "
                "then retry transcription — your audio recording is safely preserved."
            )
        else:
            default_msg = (
                "Google Gemini API key is not configured for your account. "
                "Please open Settings → API Configuration to add and verify your Gemini API key, "
                "then retry analysis — your recording and transcript are safely preserved."
            )
        super().__init__(message or default_msg)


class ApiKeyService:
    SARVAM_STT_ENDPOINT = "https://api.sarvam.ai/speech-to-text"

    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_user_settings_db()
        self.crypto = CryptoService()

    def _to_safe_status(self, provider: ApiProvider, row: Optional[dict]) -> ProviderApiKeyStatus:
        model_name = (self.settings.gemini_model.strip() or None) if provider == "gemini" else None
        if not row:
            return ProviderApiKeyStatus(
                provider=provider,
                configured=False,
                masked_key=None,
                connection_status="not_configured",
                status_message="Not configured yet. Add your API key below.",
                last_verified_at=None,
                updated_at=None,
                model_name=model_name,
            )
        return ProviderApiKeyStatus(
            provider=provider,
            configured=True,
            masked_key=row.get("masked_key"),
            connection_status=row.get("connection_status") or "saved_unverified",
            status_message=row.get("status_message"),
            last_verified_at=row.get("last_verified_at"),
            updated_at=row.get("updated_at"),
            model_name=model_name,
        )

    def _to_safe_custom_status(
        self, role: CustomProviderRole, row: Optional[dict]
    ) -> CustomProviderStatus:
        if not row:
            return CustomProviderStatus(
                role=role,
                configured=False,
                is_active=False,
                connection_status="not_configured",
                status_message=(
                    "Using default Sarvam AI for voice transcription."
                    if role == "voice"
                    else "Using default Google Gemini for meeting intelligence."
                ),
            )
        return CustomProviderStatus(
            role=role,
            configured=True,
            is_active=bool(row.get("is_active")),
            provider_name=row.get("provider_name"),
            base_url=row.get("base_url"),
            model_name=row.get("model_name"),
            masked_key=row.get("masked_key"),
            connection_status=row.get("connection_status") or "saved_unverified",
            status_message=row.get("status_message"),
            last_verified_at=row.get("last_verified_at"),
            updated_at=row.get("updated_at"),
        )

    def get_user_keys_status(self, user_id: str) -> ApiKeysListResponse:
        rows = {r["provider"]: r for r in self.db.list_api_key_rows(user_id)}
        custom_rows = {r["role"]: r for r in self.db.list_custom_provider_rows(user_id)}
        return ApiKeysListResponse(
            sarvam=self._to_safe_status("sarvam", rows.get("sarvam")),
            gemini=self._to_safe_status("gemini", rows.get("gemini")),
            custom_voice=self._to_safe_custom_status("voice", custom_rows.get("voice")),
            custom_llm=self._to_safe_custom_status("llm", custom_rows.get("llm")),
            environment="production" if self.settings.is_production else "development",
        )

    # ---------------- Per-User Custom Voice / LLM Providers ----------------
    def save_custom_provider(
        self,
        user_id: str,
        role: CustomProviderRole,
        provider_name: str,
        raw_key: str,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        is_active: bool = True,
    ) -> CustomProviderStatus:
        cleaned_key = (raw_key or "").strip()
        if len(cleaned_key) < 6:
            raise ValueError("API key appears too short. Please paste the complete key.")
        if any(ch.isspace() for ch in cleaned_key):
            raise ValueError("API key must not contain spaces or line breaks.")

        eff_base, eff_model = resolve_base_url_and_model(provider_name, base_url, model_name)
        if not eff_base:
            raise ValueError("Please provide a valid Base URL for this custom provider.")

        encrypted = self.crypto.encrypt(cleaned_key)
        masked = self.crypto.mask_api_key(cleaned_key)
        row = self.db.upsert_custom_provider(
            user_id=user_id,
            role=role,
            provider_name=provider_name.strip(),
            base_url=eff_base,
            model_name=eff_model or None,
            encrypted_api_key=encrypted,
            masked_key=masked,
            is_active=is_active,
            connection_status="saved_unverified",
            status_message=f"Custom {role.upper()} provider '{provider_name.strip()}' saved securely. Click 'Test Connection' to verify.",
        )
        return self._to_safe_custom_status(role, row)

    def set_custom_provider_active(
        self, user_id: str, role: CustomProviderRole, is_active: bool
    ) -> CustomProviderStatus:
        updated = self.db.set_custom_provider_active(user_id, role, is_active)
        if not updated:
            raise ValueError(f"No custom {role} provider is configured yet.")
        return self._to_safe_custom_status(role, updated)

    def delete_custom_provider(self, user_id: str, role: CustomProviderRole) -> CustomProviderStatus:
        self.db.delete_custom_provider(user_id, role)
        return self._to_safe_custom_status(role, None)

    def test_custom_provider(
        self,
        user_id: str,
        role: CustomProviderRole,
        provider_name: Optional[str] = None,
        candidate_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> CustomProviderTestResponse:
        persist = False
        if candidate_key and candidate_key.strip():
            raw_key = candidate_key.strip()
            masked = self.crypto.mask_api_key(raw_key)
            eff_provider = (provider_name or "").strip()
            eff_base = base_url
            eff_model = model_name
        else:
            row = self.db.get_custom_provider_row(user_id, role)
            if not row:
                return CustomProviderTestResponse(
                    role=role,
                    ok=False,
                    connection_status="not_configured",
                    message=f"No custom {role} provider is saved yet.",
                )
            try:
                raw_key = self.crypto.decrypt(row["encrypted_api_key"])
            except EncryptionConfigurationError as exc:
                return CustomProviderTestResponse(
                    role=role,
                    provider_name=row.get("provider_name"),
                    ok=False,
                    connection_status="connection_error",
                    message=str(exc),
                    masked_key=row.get("masked_key"),
                )
            masked = row.get("masked_key")
            eff_provider = provider_name or row.get("provider_name") or ""
            eff_base = base_url or row.get("base_url")
            eff_model = model_name or row.get("model_name")
            persist = True

        result = test_custom_provider_connection(
            role=role,
            provider_name=eff_provider,
            raw_key=raw_key,
            base_url=eff_base,
            model_name=eff_model,
            masked=masked,
        )
        if persist:
            updated = self.db.update_custom_provider_status(
                user_id=user_id,
                role=role,
                connection_status=result.connection_status,
                status_message=result.message,
                verified=result.ok,
            )
            if updated:
                result.last_verified_at = updated.get("last_verified_at")
        elif result.ok:
            result.last_verified_at = utc_now_iso()
        return result

    def resolve_active_custom_provider(
        self, user_id: Optional[str], role: CustomProviderRole
    ) -> Optional[dict]:
        """Return decrypted custom provider config ONLY if the user has saved & activated one."""
        if not user_id:
            return None
        row = self.db.get_custom_provider_row(user_id, role)
        if not row or not row.get("is_active") or not row.get("encrypted_api_key"):
            return None
        return {
            "provider_name": row["provider_name"],
            "base_url": row.get("base_url"),
            "model_name": row.get("model_name"),
            "api_key": self.crypto.decrypt(row["encrypted_api_key"]),
        }

    def save_user_key(self, user_id: str, provider: ApiProvider, raw_key: str) -> ProviderApiKeyStatus:
        cleaned = (raw_key or "").strip()
        if len(cleaned) < 6:
            raise ValueError("API key appears too short. Please paste the full key from your provider dashboard.")
        if any(ch.isspace() for ch in cleaned):
            raise ValueError("API key must not contain spaces or line breaks.")

        encrypted = self.crypto.encrypt(cleaned)
        masked = self.crypto.mask_api_key(cleaned)
        # Never falsely mark as 'connected' until explicitly tested!
        row = self.db.upsert_api_key(
            user_id=user_id,
            provider=provider,
            encrypted_api_key=encrypted,
            masked_key=masked,
            connection_status="saved_unverified",
            status_message="API key saved securely. Click 'Test Connection' to verify it.",
        )
        return self._to_safe_status(provider, row)

    def delete_user_key(self, user_id: str, provider: ApiProvider) -> ProviderApiKeyStatus:
        self.db.delete_api_key(user_id, provider)
        return self._to_safe_status(provider, None)

    def resolve_key_for_user(
        self,
        user_id: Optional[str],
        provider: ApiProvider,
        allow_env_fallback_for_cli: bool = False,
    ) -> str:
        """Decrypt and return the authenticated user's configured provider API key.

        - User's own encrypted key ALWAYS takes precedence.
        - In production, NEVER falls back to developer server keys.
        - In development, only falls back to `.env` if `ALLOW_DEV_API_KEY_FALLBACK=true`
          or an internal CLI script explicitly requests `allow_env_fallback_for_cli=True` with `user_id=None`.
        """
        if user_id:
            row = self.db.get_api_key_row(user_id, provider)
            if row and row.get("encrypted_api_key"):
                return self.crypto.decrypt(row["encrypted_api_key"])

        can_fallback = (
            not self.settings.is_production
            and (
                self.settings.allow_dev_api_key_fallback
                or (allow_env_fallback_for_cli and not user_id)
            )
        )
        if can_fallback:
            env_key = (
                self.settings.sarvam_api_key.strip()
                if provider == "sarvam"
                else self.settings.gemini_api_key.strip()
            )
            if env_key:
                return env_key

        raise MissingUserApiKeyError(provider)

    # ---------------- Lightweight Provider Connection Testing ----------------
    def test_user_key(
        self,
        user_id: str,
        provider: ApiProvider,
        candidate_key: Optional[str] = None,
    ) -> ApiKeyTestResponse:
        persist_result = False
        masked: Optional[str] = None

        if candidate_key and candidate_key.strip():
            raw_key = candidate_key.strip()
            masked = self.crypto.mask_api_key(raw_key)
        else:
            row = self.db.get_api_key_row(user_id, provider)
            if not row:
                return ApiKeyTestResponse(
                    provider=provider,
                    ok=False,
                    connection_status="not_configured",
                    message=f"No {provider.title()} API key is saved yet. Enter and save your key first.",
                    model_name=self.settings.gemini_model.strip() if provider == "gemini" else None,
                )
            try:
                raw_key = self.crypto.decrypt(row["encrypted_api_key"])
            except EncryptionConfigurationError as exc:
                return ApiKeyTestResponse(
                    provider=provider,
                    ok=False,
                    connection_status="connection_error",
                    message=str(exc),
                    masked_key=row.get("masked_key"),
                )
            masked = row.get("masked_key")
            persist_result = True

        if provider == "sarvam":
            result = self._test_sarvam_key(raw_key, masked)
        else:
            result = self._test_gemini_key(raw_key, masked)

        if persist_result:
            updated = self.db.update_connection_status(
                user_id=user_id,
                provider=provider,
                connection_status=result.connection_status,
                status_message=result.message,
                verified=result.ok,
            )
            if updated:
                result.last_verified_at = updated.get("last_verified_at")
        elif result.ok:
            result.last_verified_at = utc_now_iso()

        return result

    def _test_sarvam_key(self, raw_key: str, masked: Optional[str]) -> ApiKeyTestResponse:
        """Lightweight authenticated check against Sarvam AI using `api-subscription-key`.

        Sends a minimal request without an audio file to the STT endpoint so Sarvam's
        authentication gateway validates the subscription key without starting any transcription
        or consuming credits:
        - 401/403 => Invalid API key / Authentication failed
        - 400/422 => Authenticated successfully (request rejected only because no audio payload was sent)
        - 429/5xx => Provider rate-limited or temporarily unavailable
        """
        try:
            resp = requests.post(
                self.SARVAM_STT_ENDPOINT,
                headers={"api-subscription-key": raw_key},
                data={"model": "saaras:v4"},
                timeout=15,
            )
        except requests.Timeout:
            return ApiKeyTestResponse(
                provider="sarvam",
                ok=False,
                connection_status="connection_error",
                message="Connection to Sarvam AI timed out. Please check your internet connection and retry.",
                masked_key=masked,
            )
        except requests.RequestException as exc:
            safe_err = self.crypto.sanitize_secrets(str(exc), [raw_key])
            return ApiKeyTestResponse(
                provider="sarvam",
                ok=False,
                connection_status="connection_error",
                message=f"Could not reach Sarvam AI servers: {safe_err[:180]}",
                masked_key=masked,
            )

        code = resp.status_code
        body_low = (resp.text or "").lower()

        if code == 401 or "invalid" in body_low and "key" in body_low:
            return ApiKeyTestResponse(
                provider="sarvam",
                ok=False,
                connection_status="invalid_api_key",
                message="Invalid Sarvam AI API key. Please check your key in the Sarvam Dashboard and try again.",
                masked_key=masked,
            )
        if code == 403 or "unauthorized" in body_low or "subscription" in body_low and "denied" in body_low:
            return ApiKeyTestResponse(
                provider="sarvam",
                ok=False,
                connection_status="authentication_failed",
                message="Sarvam AI authentication failed (access denied). Verify your subscription key permissions.",
                masked_key=masked,
            )
        if code in (200, 400, 422):
            return ApiKeyTestResponse(
                provider="sarvam",
                ok=True,
                connection_status="connected",
                message="Connected! Sarvam AI accepted your subscription key (verified via lightweight auth check with zero credits consumed).",
                masked_key=masked,
            )
        if code == 429 or code >= 500:
            return ApiKeyTestResponse(
                provider="sarvam",
                ok=False,
                connection_status="provider_unavailable",
                message=f"Sarvam AI is temporarily unavailable or rate-limited (HTTP {code}). Try again shortly.",
                masked_key=masked,
            )
        return ApiKeyTestResponse(
            provider="sarvam",
            ok=False,
            connection_status="connection_error",
            message=f"Unexpected response from Sarvam AI (HTTP {code}).",
            masked_key=masked,
        )

    def _test_gemini_key(self, raw_key: str, masked: Optional[str]) -> ApiKeyTestResponse:
        """Lightweight Gemini SDK validation checking BOTH API key auth AND configured GEMINI_MODEL access."""
        model = self.settings.gemini_model.strip() or "gemini-2.5-flash"
        try:
            client = genai.Client(api_key=raw_key)
            # models.get() verifies authentication & model availability with zero token consumption
            info = client.models.get(model=model)
            resolved_name = getattr(info, "name", None) or model
            return ApiKeyTestResponse(
                provider="gemini",
                ok=True,
                connection_status="connected",
                message=f"Connected! Gemini API key is valid and model '{model}' is accessible.",
                masked_key=masked,
                model_name=resolved_name.replace("models/", ""),
            )
        except genai_errors.APIError as exc:
            err_text = self.crypto.sanitize_secrets(str(exc), [raw_key])
            err_low = err_text.lower()
            code = getattr(exc, "code", None)
            if code == 401 or "api_key_invalid" in err_low or "api key not valid" in err_low or "invalid api key" in err_low:
                return ApiKeyTestResponse(
                    provider="gemini",
                    ok=False,
                    connection_status="invalid_api_key",
                    message="Invalid Google Gemini API key. Copy a valid key from Google AI Studio and try again.",
                    masked_key=masked,
                    model_name=model,
                )
            if code == 403 or "permission" in err_low or "forbidden" in err_low:
                return ApiKeyTestResponse(
                    provider="gemini",
                    ok=False,
                    connection_status="authentication_failed",
                    message=f"Gemini authentication failed or model '{model}' is not permitted for this API key.",
                    masked_key=masked,
                    model_name=model,
                )
            if code == 404 or "not found" in err_low:
                return ApiKeyTestResponse(
                    provider="gemini",
                    ok=False,
                    connection_status="authentication_failed",
                    message=f"API key authenticated, but configured model '{model}' was not found or is unavailable for this account.",
                    masked_key=masked,
                    model_name=model,
                )
            if code == 429 or "quota" in err_low or "rate" in err_low or (code and code >= 500):
                return ApiKeyTestResponse(
                    provider="gemini",
                    ok=False,
                    connection_status="provider_unavailable",
                    message="Gemini API quota/rate limit exceeded or service temporarily unavailable. Please check Google AI Studio quota.",
                    masked_key=masked,
                    model_name=model,
                )
            return ApiKeyTestResponse(
                provider="gemini",
                ok=False,
                connection_status="connection_error",
                message=f"Gemini validation error: {err_text[:180]}",
                masked_key=masked,
                model_name=model,
            )
        except Exception as exc:
            safe_err = self.crypto.sanitize_secrets(str(exc), [raw_key])
            return ApiKeyTestResponse(
                provider="gemini",
                ok=False,
                connection_status="connection_error",
                message=f"Could not connect to Google Gemini: {safe_err[:180]}",
                masked_key=masked,
                model_name=model,
            )
