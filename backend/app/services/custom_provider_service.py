"""Custom Alternative Voice (STT) & LLM Provider Execution and Lightweight Connection Testing.

Supports users who opt out of the default Sarvam AI / Google Gemini providers and supply
their own provider + API key:
- Voice (STT): OpenAI Whisper, Groq Whisper, Deepgram, or any OpenAI-compatible STT endpoint.
- LLM: OpenAI, Anthropic Claude, Groq, OpenRouter, or any OpenAI-compatible Chat Completions endpoint.

All credentials are encrypted per user in `user_custom_providers` and never logged or exposed.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests
from pydantic import ValidationError

from app.schemas.intelligence import CustomerIntelligenceSchema
from app.schemas.settings import CustomProviderRole, CustomProviderTestResponse
from app.services.crypto_service import CryptoService
from app.services.sarvam_service import SarvamTranscriptionResult

logger = logging.getLogger(__name__)


DEFAULT_PROVIDER_CONFIGS: Dict[str, Dict[str, str]] = {
    # Voice (STT)
    "openai_whisper": {"base_url": "https://api.openai.com/v1", "model": "whisper-1", "label": "OpenAI Whisper"},
    "groq_whisper": {"base_url": "https://api.groq.com/openai/v1", "model": "whisper-large-v3", "label": "Groq Whisper"},
    "deepgram": {"base_url": "https://api.deepgram.com/v1", "model": "nova-2", "label": "Deepgram"},
    "custom_stt": {"base_url": "", "model": "whisper-1", "label": "Custom OpenAI-Compatible STT"},
    # LLM
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini", "label": "OpenAI"},
    "anthropic": {"base_url": "https://api.anthropic.com/v1", "model": "claude-3-5-sonnet-latest", "label": "Anthropic Claude"},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "model": "llama-3.3-70b-versatile", "label": "Groq"},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini", "label": "OpenRouter"},
    "custom_llm": {"base_url": "", "model": "gpt-4o-mini", "label": "Custom OpenAI-Compatible LLM"},
}


class CustomProviderError(RuntimeError):
    """Raised when a custom Voice or LLM provider call fails."""


def resolve_base_url_and_model(
    provider_name: str, base_url: Optional[str], model_name: Optional[str]
) -> Tuple[str, str]:
    key = (provider_name or "").strip().lower()
    defaults = DEFAULT_PROVIDER_CONFIGS.get(key, {})
    eff_base = (base_url or "").strip().rstrip("/") or defaults.get("base_url", "")
    eff_model = (model_name or "").strip() or defaults.get("model", "")
    return eff_base, eff_model


def test_custom_provider_connection(
    role: CustomProviderRole,
    provider_name: str,
    raw_key: str,
    base_url: Optional[str],
    model_name: Optional[str],
    masked: Optional[str],
) -> CustomProviderTestResponse:
    """Perform a lightweight authenticated check (zero transcription credits / zero LLM tokens)."""
    pkey = (provider_name or "").strip().lower()
    eff_base, eff_model = resolve_base_url_and_model(pkey, base_url, model_name)

    if not eff_base:
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=False,
            connection_status="connection_error",
            message="Base URL is required for a custom endpoint (e.g. https://api.openai.com/v1).",
            masked_key=masked,
            model_name=eff_model or None,
        )

    try:
        if pkey == "deepgram":
            resp = requests.get(
                f"{eff_base}/projects",
                headers={"Authorization": f"Token {raw_key}"},
                timeout=15,
            )
        elif pkey == "anthropic":
            resp = requests.get(
                f"{eff_base}/models",
                headers={
                    "x-api-key": raw_key,
                    "anthropic-version": "2023-06-01",
                },
                timeout=15,
            )
        else:
            # OpenAI, Groq, OpenRouter, and OpenAI-compatible gateways
            resp = requests.get(
                f"{eff_base}/models",
                headers={"Authorization": f"Bearer {raw_key}"},
                timeout=15,
            )
    except requests.Timeout:
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=False,
            connection_status="connection_error",
            message=f"Connection to {provider_name} timed out. Check the Base URL and network connectivity.",
            masked_key=masked,
            model_name=eff_model or None,
        )
    except requests.RequestException as exc:
        safe_err = CryptoService.sanitize_secrets(str(exc), [raw_key])
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=False,
            connection_status="connection_error",
            message=f"Could not reach {provider_name}: {safe_err[:160]}",
            masked_key=masked,
            model_name=eff_model or None,
        )

    code = resp.status_code
    if code == 401:
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=False,
            connection_status="invalid_api_key",
            message=f"Invalid API key for {provider_name}. Please verify the key from your provider dashboard.",
            masked_key=masked,
            model_name=eff_model or None,
        )
    if code == 403:
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=False,
            connection_status="authentication_failed",
            message=f"Authentication failed / permission denied by {provider_name}.",
            masked_key=masked,
            model_name=eff_model or None,
        )
    if 200 <= code < 300:
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=True,
            connection_status="connected",
            message=f"Connected! {provider_name} authenticated successfully (model: {eff_model or 'default'}).",
            masked_key=masked,
            model_name=eff_model or None,
        )
    if code == 429 or code >= 500:
        return CustomProviderTestResponse(
            role=role,
            provider_name=provider_name,
            ok=False,
            connection_status="provider_unavailable",
            message=f"{provider_name} is rate-limited or temporarily unavailable (HTTP {code}).",
            masked_key=masked,
            model_name=eff_model or None,
        )
    return CustomProviderTestResponse(
        role=role,
        provider_name=provider_name,
        ok=False,
        connection_status="connection_error",
        message=f"Unexpected HTTP {code} from {provider_name}. Check your Base URL.",
        masked_key=masked,
        model_name=eff_model or None,
    )


def transcribe_with_custom_voice_provider(
    provider_name: str,
    api_key: str,
    base_url: Optional[str],
    model_name: Optional[str],
    audio_path: Path,
    mime_type: str,
    language_code: str = "ta-IN",
    duration_seconds: Optional[float] = None,
) -> SarvamTranscriptionResult:
    """Transcribe audio using the user's configured custom STT provider (OpenAI/Groq Whisper, Deepgram, or compatible)."""
    pkey = (provider_name or "").strip().lower()
    eff_base, eff_model = resolve_base_url_and_model(pkey, base_url, model_name)
    if not eff_base:
        raise CustomProviderError(f"Custom voice provider '{provider_name}' is missing a Base URL.")

    short_lang = (language_code or "en").split("-")[0].lower()
    try:
        if pkey == "deepgram":
            params = {"model": eff_model or "nova-2", "smart_format": "true"}
            if short_lang and short_lang != "unknown":
                params["language"] = short_lang
            with open(audio_path, "rb") as f:
                resp = requests.post(
                    f"{eff_base}/listen",
                    params=params,
                    headers={
                        "Authorization": f"Token {api_key}",
                        "Content-Type": mime_type or "audio/webm",
                    },
                    data=f.read(),
                    timeout=180,
                )
            if resp.status_code != 200:
                safe = CryptoService.sanitize_secrets(resp.text[:300], [api_key])
                raise CustomProviderError(f"Deepgram STT error ({resp.status_code}): {safe}")
            payload = resp.json()
            transcript = (
                payload.get("results", {})
                .get("channels", [{}])[0]
                .get("alternatives", [{}])[0]
                .get("transcript", "")
                .strip()
            )
        else:
            # OpenAI Whisper / Groq Whisper / OpenAI-compatible /audio/transcriptions
            data: Dict[str, Any] = {"model": eff_model or "whisper-1"}
            if short_lang and short_lang not in ("unknown", "auto"):
                data["language"] = short_lang
            with open(audio_path, "rb") as f:
                resp = requests.post(
                    f"{eff_base}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    data=data,
                    files={"file": (audio_path.name, f, mime_type or "audio/webm")},
                    timeout=180,
                )
            if resp.status_code != 200:
                safe = CryptoService.sanitize_secrets(resp.text[:300], [api_key])
                raise CustomProviderError(f"{provider_name} STT error ({resp.status_code}): {safe}")
            payload = resp.json()
            transcript = (payload.get("text") or payload.get("transcript") or "").strip()
    except CustomProviderError:
        raise
    except Exception as exc:
        safe = CryptoService.sanitize_secrets(str(exc), [api_key])
        raise CustomProviderError(f"Custom voice transcription failed ({provider_name}): {safe}") from exc

    if not transcript:
        raise CustomProviderError(f"{provider_name} returned an empty transcript.")

    label = DEFAULT_PROVIDER_CONFIGS.get(pkey, {}).get("label") or provider_name
    return SarvamTranscriptionResult(
        transcript=transcript,
        language_code=language_code,
        provider=f"{label} ({eff_model})",
        mode="custom",
        workflow="custom",
        duration_seconds=duration_seconds,
        diarized_segments=None,
    )


def analyze_with_custom_llm_provider(
    provider_name: str,
    api_key: str,
    base_url: Optional[str],
    model_name: Optional[str],
    prompt: str,
) -> Tuple[CustomerIntelligenceSchema, str]:
    """Run grounded InsureVoice JSON analysis via the user's configured custom LLM provider."""
    pkey = (provider_name or "").strip().lower()
    eff_base, eff_model = resolve_base_url_and_model(pkey, base_url, model_name)
    if not eff_base or not eff_model:
        raise CustomProviderError(f"Custom LLM provider '{provider_name}' requires both a Base URL and Model Name.")

    try:
        if pkey == "anthropic":
            resp = requests.post(
                f"{eff_base}/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": eff_model,
                    "max_tokens": 4096,
                    "temperature": 0.2,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=120,
            )
            if resp.status_code != 200:
                safe = CryptoService.sanitize_secrets(resp.text[:300], [api_key])
                raise CustomProviderError(f"Anthropic API error ({resp.status_code}): {safe}")
            content_blocks = resp.json().get("content") or []
            raw_text = "".join(b.get("text", "") for b in content_blocks if isinstance(b, dict)).strip()
        else:
            # OpenAI, Groq, OpenRouter, and OpenAI-compatible /chat/completions
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            if pkey == "openrouter":
                headers["HTTP-Referer"] = "https://insurevoice.app"
                headers["X-Title"] = "Voxara"

            body: Dict[str, Any] = {
                "model": eff_model,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": "Return valid JSON only matching the requested schema."},
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
            }
            resp = requests.post(f"{eff_base}/chat/completions", headers=headers, json=body, timeout=120)
            if resp.status_code == 400 and "response_format" in (resp.text or "").lower():
                body.pop("response_format", None)
                resp = requests.post(f"{eff_base}/chat/completions", headers=headers, json=body, timeout=120)

            if resp.status_code != 200:
                safe = CryptoService.sanitize_secrets(resp.text[:300], [api_key])
                raise CustomProviderError(f"{provider_name} API error ({resp.status_code}): {safe}")
            raw_text = (
                resp.json().get("choices", [{}])[0].get("message", {}).get("content", "") or ""
            ).strip()
    except CustomProviderError:
        raise
    except Exception as exc:
        safe = CryptoService.sanitize_secrets(str(exc), [api_key])
        raise CustomProviderError(f"Custom LLM request failed ({provider_name}): {safe}") from exc

    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.lower().startswith("json"):
            raw_text = raw_text[4:].strip()

    try:
        parsed = json.loads(raw_text)
        validated = CustomerIntelligenceSchema.model_validate(parsed)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise CustomProviderError(f"{provider_name} returned invalid structured JSON: {exc}") from exc

    label = DEFAULT_PROVIDER_CONFIGS.get(pkey, {}).get("label") or provider_name
    return validated, f"{label}:{eff_model}"
