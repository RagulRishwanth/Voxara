"""Authenticated Symmetric Encryption (Fernet AES-128-CBC + HMAC-SHA256) & Key Masking Service.

Encryption secret is read ONLY from server environment variables (`API_KEY_ENCRYPTION_SECRET`),
never stored in the database alongside encrypted credentials.
"""

from __future__ import annotations

import base64
import hashlib
import logging
from typing import Iterable

from cryptography.fernet import Fernet, InvalidToken

from app.config.settings import get_settings

logger = logging.getLogger(__name__)
_DEV_WARNING_LOGGED = False


class EncryptionConfigurationError(RuntimeError):
    """Raised when server-side encryption secret is missing or invalid."""


class CryptoService:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _get_fernet(self) -> Fernet:
        global _DEV_WARNING_LOGGED
        raw_secret = (self.settings.api_key_encryption_secret or "").strip()

        if not raw_secret:
            if self.settings.is_production:
                raise EncryptionConfigurationError(
                    "API_KEY_ENCRYPTION_SECRET environment variable must be configured in production."
                )
            # Local development fallback derived outside the database (never written to DB)
            if not _DEV_WARNING_LOGGED:
                logger.warning(
                    "API_KEY_ENCRYPTION_SECRET not set in .env; using local development encryption key. "
                    "Set a strong API_KEY_ENCRYPTION_SECRET in production deployments."
                )
                _DEV_WARNING_LOGGED = True
            seed = f"insurevoice-local-dev-fernet-v1::{self.settings.local_data_dir}".encode("utf-8")
            key_bytes = base64.urlsafe_b64encode(hashlib.sha256(seed).digest())
            return Fernet(key_bytes)

        # Accept either a valid Fernet key directly or derive a 32-byte Fernet key via SHA-256
        try:
            return Fernet(raw_secret.encode("utf-8"))
        except Exception:
            derived = base64.urlsafe_b64encode(hashlib.sha256(raw_secret.encode("utf-8")).digest())
            return Fernet(derived)

    def encrypt(self, plaintext: str) -> str:
        cleaned = (plaintext or "").strip()
        if not cleaned:
            raise ValueError("Cannot encrypt an empty API key.")
        token = self._get_fernet().encrypt(cleaned.encode("utf-8"))
        return token.decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        if not ciphertext:
            raise ValueError("Encrypted API key is empty.")
        try:
            plain = self._get_fernet().decrypt(ciphertext.encode("utf-8"))
            return plain.decode("utf-8")
        except InvalidToken as exc:
            raise EncryptionConfigurationError(
                "Stored API key could not be decrypted. Please re-enter and save your API key in Settings."
            ) from exc

    @staticmethod
    def mask_api_key(raw_key: str) -> str:
        """Return a safe masked identifier (e.g., `sk_************abcd` or `AIza************1234`)."""
        k = (raw_key or "").strip()
        if len(k) <= 4:
            return "****"
        if len(k) <= 8:
            return f"{'*' * (len(k) - 4)}{k[-4:]}"
        # Keep short safe prefix (e.g. 'sk_' or first 3 chars) + asterisks + last 4 chars
        prefix = k[:3]
        if len(k) >= 12 and k[3] in ("_", "-"):
            prefix = k[:4]
        return f"{prefix}{'*' * 12}{k[-4:]}"

    @staticmethod
    def sanitize_secrets(message: str, secrets: Iterable[str]) -> str:
        """Ensure raw API keys never appear in logs or error strings."""
        safe = str(message or "")
        for sec in secrets:
            s = (sec or "").strip()
            if len(s) >= 6 and s in safe:
                safe = safe.replace(s, "[REDACTED_API_KEY]")
        return safe
