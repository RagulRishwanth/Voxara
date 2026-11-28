"""Pydantic schemas for User Settings: Encrypted API Keys & Theme Preferences."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


ApiProvider = Literal["sarvam", "gemini"]
CustomProviderRole = Literal["voice", "llm"]
ThemeMode = Literal["light", "dark"]
ApiConnectionStatus = Literal[
    "not_configured",
    "saved_unverified",
    "connected",
    "invalid_api_key",
    "authentication_failed",
    "provider_unavailable",
    "connection_error",
]


class UserPreferencesResponse(BaseModel):
    theme: ThemeMode = "light"
    updated_at: Optional[str] = None


class UserPreferencesUpdateRequest(BaseModel):
    theme: ThemeMode


class SaveApiKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=6, max_length=512)


class TestApiKeyRequest(BaseModel):
    # Optional unsaved key to test before/during save; when omitted, tests the user's saved encrypted key
    api_key: Optional[str] = Field(default=None, min_length=6, max_length=512)


class ProviderApiKeyStatus(BaseModel):
    """Safe API key status payload — NEVER includes decrypted or full credentials."""

    provider: ApiProvider
    configured: bool = False
    masked_key: Optional[str] = None
    connection_status: ApiConnectionStatus = "not_configured"
    status_message: Optional[str] = None
    last_verified_at: Optional[str] = None
    updated_at: Optional[str] = None
    model_name: Optional[str] = None


class CustomProviderSaveRequest(BaseModel):
    provider_name: str = Field(..., min_length=2, max_length=80)
    api_key: str = Field(..., min_length=6, max_length=512)
    base_url: Optional[str] = Field(default=None, max_length=300)
    model_name: Optional[str] = Field(default=None, max_length=120)
    is_active: bool = True


class CustomProviderTestRequest(BaseModel):
    provider_name: Optional[str] = Field(default=None, max_length=80)
    api_key: Optional[str] = Field(default=None, min_length=6, max_length=512)
    base_url: Optional[str] = Field(default=None, max_length=300)
    model_name: Optional[str] = Field(default=None, max_length=120)


class CustomProviderActivateRequest(BaseModel):
    is_active: bool


class CustomProviderStatus(BaseModel):
    """Safe custom provider status payload — NEVER includes decrypted API key."""

    role: CustomProviderRole
    configured: bool = False
    is_active: bool = False
    provider_name: Optional[str] = None
    base_url: Optional[str] = None
    model_name: Optional[str] = None
    masked_key: Optional[str] = None
    connection_status: ApiConnectionStatus = "not_configured"
    status_message: Optional[str] = None
    last_verified_at: Optional[str] = None
    updated_at: Optional[str] = None


class CustomProviderTestResponse(BaseModel):
    role: CustomProviderRole
    provider_name: Optional[str] = None
    ok: bool
    connection_status: ApiConnectionStatus
    message: str
    masked_key: Optional[str] = None
    last_verified_at: Optional[str] = None
    model_name: Optional[str] = None


class ApiKeysListResponse(BaseModel):
    sarvam: ProviderApiKeyStatus
    gemini: ProviderApiKeyStatus
    custom_voice: CustomProviderStatus
    custom_llm: CustomProviderStatus
    environment: str = "development"


class ApiKeyTestResponse(BaseModel):
    provider: ApiProvider
    ok: bool
    connection_status: ApiConnectionStatus
    message: str
    masked_key: Optional[str] = None
    last_verified_at: Optional[str] = None
    model_name: Optional[str] = None
