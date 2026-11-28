"""Authentication service supporting Supabase Auth and safe local Development Mode."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Optional

from supabase import create_client

from app.config.settings import get_settings
from app.database.local_db import LocalSQLiteRepository
from app.database.supabase import get_db_repository
from app.schemas.auth import AgentUser, AuthResponse


class AuthError(ValueError):
    """Raised on authentication failures."""


# Process-local HMAC secret for dev tokens (safe local development only)
_DEV_TOKEN_SECRET = hashlib.sha256(b"insurevoice-local-dev-session-v1").digest()


def _hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    expected = _hash_password(password, salt)
    return hmac.compare_digest(expected, stored)


def _create_dev_token(user: AgentUser) -> str:
    payload = {
        "sub": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "agency_name": user.agency_name,
        "phone": user.phone,
        "auth_mode": "dev",
        "exp": int(time.time()) + 86400 * 7,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = hmac.new(_DEV_TOKEN_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"dev.{b64}.{sig}"


def verify_dev_token(token: str) -> Optional[AgentUser]:
    if not token.startswith("dev."):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    _, b64, sig = parts
    expected_sig = hmac.new(_DEV_TOKEN_SECRET, b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return AgentUser(
            id=payload["sub"],
            email=payload["email"],
            full_name=payload["full_name"],
            agency_name=payload.get("agency_name"),
            phone=payload.get("phone"),
            auth_mode="dev",
        )
    except Exception:
        return None


class AuthService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.db = get_db_repository()

    def _get_supabase_auth_client(self):
        return create_client(self.settings.supabase_url, self.settings.supabase_anon_key)

    def _ensure_default_dev_agent(self) -> None:
        if isinstance(self.db, LocalSQLiteRepository):
            existing = self.db.get_dev_user_by_email("agent@insurevoice.in")
            if not existing:
                self.db.create_dev_user(
                    email="agent@insurevoice.in",
                    password_hash=_hash_password("InsureVoice@2026"),
                    full_name="Karthik Subramanian",
                    agency_name="Belief Insurance Advisory",
                    phone="+91 98400 12345",
                )

    def login(self, email: str, password: str) -> AuthResponse:
        if self.settings.supabase_auth_configured:
            try:
                client = self._get_supabase_auth_client()
                res = client.auth.sign_in_with_password({"email": email, "password": password})
                if not res.session or not res.user:
                    raise AuthError("Invalid email or password.")
                meta = res.user.user_metadata or {}
                user = AgentUser(
                    id=str(res.user.id),
                    email=res.user.email or email,
                    full_name=meta.get("full_name") or email.split("@")[0].title(),
                    agency_name=meta.get("agency_name"),
                    phone=meta.get("phone"),
                    auth_mode="supabase",
                )
                return AuthResponse(access_token=res.session.access_token, user=user)
            except AuthError:
                raise
            except Exception as exc:
                raise AuthError(f"Authentication failed: {exc}") from exc

        if not self.settings.dev_auth_mode:
            raise AuthError("Supabase authentication is not configured and DEV_AUTH_MODE is disabled.")

        self._ensure_default_dev_agent()
        if isinstance(self.db, LocalSQLiteRepository):
            row = self.db.get_dev_user_by_email(email)
            if not row or not _verify_password(password, row["password_hash"]):
                raise AuthError("Invalid email or password. Try agent@insurevoice.in / InsureVoice@2026 or register a new account.")
            user = AgentUser(
                id=row["id"],
                email=row["email"],
                full_name=row["full_name"],
                agency_name=row.get("agency_name"),
                phone=row.get("phone"),
                auth_mode="dev",
            )
            return AuthResponse(
                access_token=_create_dev_token(user),
                user=user,
                message="Signed in using Local Development Mode.",
            )
        raise AuthError("Local development auth requires local repository or Supabase Auth configuration.")

    def register(
        self, full_name: str, email: str, password: str, agency_name: Optional[str] = None, phone: Optional[str] = None
    ) -> AuthResponse:
        if self.settings.supabase_auth_configured:
            try:
                client = self._get_supabase_auth_client()
                res = client.auth.sign_up(
                    {
                        "email": email,
                        "password": password,
                        "options": {
                            "data": {
                                "full_name": full_name,
                                "agency_name": agency_name,
                                "phone": phone,
                            }
                        },
                    }
                )
                if not res.user:
                    raise AuthError("Could not register account.")
                user = AgentUser(
                    id=str(res.user.id),
                    email=res.user.email or email,
                    full_name=full_name,
                    agency_name=agency_name,
                    phone=phone,
                    auth_mode="supabase",
                )
                token = res.session.access_token if res.session else ""
                msg = (
                    "Account created successfully."
                    if token
                    else "Account created. Please verify your email before logging in."
                )
                return AuthResponse(access_token=token, user=user, message=msg)
            except AuthError:
                raise
            except Exception as exc:
                raise AuthError(f"Registration failed: {exc}") from exc

        if not self.settings.dev_auth_mode:
            raise AuthError("Supabase authentication is not configured.")

        if isinstance(self.db, LocalSQLiteRepository):
            if self.db.get_dev_user_by_email(email):
                raise AuthError("An account with this email already exists.")
            row = self.db.create_dev_user(
                email=email,
                password_hash=_hash_password(password),
                full_name=full_name,
                agency_name=agency_name,
                phone=phone,
            )
            user = AgentUser(
                id=row["id"],
                email=row["email"],
                full_name=row["full_name"],
                agency_name=row.get("agency_name"),
                phone=row.get("phone"),
                auth_mode="dev",
            )
            return AuthResponse(
                access_token=_create_dev_token(user),
                user=user,
                message="Account registered in Local Development Mode.",
            )
        raise AuthError("Registration unavailable.")

    def forgot_password(self, email: str) -> str:
        if self.settings.supabase_auth_configured:
            try:
                client = self._get_supabase_auth_client()
                client.auth.reset_password_for_email(
                    email,
                    options={"redirect_to": f"{self.settings.frontend_url.rstrip('/')}/login"},
                )
                return "If an account exists for this email, a password reset link has been sent."
            except Exception as exc:
                raise AuthError(f"Could not initiate password reset: {exc}") from exc
        return (
            "Development Mode: Password reset emails require Supabase Auth configuration. "
            "You can sign in with the demo agent account (agent@insurevoice.in / InsureVoice@2026) or register a new local account."
        )

    def get_current_user(self, token: Optional[str]) -> Optional[AgentUser]:
        if not token:
            return None
        if token.startswith("dev."):
            return verify_dev_token(token)
        if self.settings.supabase_auth_configured:
            try:
                client = self._get_supabase_auth_client()
                res = client.auth.get_user(token)
                if res and res.user:
                    meta = res.user.user_metadata or {}
                    return AgentUser(
                        id=str(res.user.id),
                        email=res.user.email or "",
                        full_name=meta.get("full_name") or (res.user.email or "Agent").split("@")[0].title(),
                        agency_name=meta.get("agency_name"),
                        phone=meta.get("phone"),
                        auth_mode="supabase",
                    )
            except Exception:
                return None
        return None
