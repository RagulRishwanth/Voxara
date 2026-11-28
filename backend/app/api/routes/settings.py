"""Authenticated User Settings endpoints: Per-User Encrypted API Keys & Theme Preferences."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_required_agent
from app.database.user_settings_db import get_user_settings_db
from app.schemas.auth import AgentUser
from app.schemas.settings import (
    ApiKeyTestResponse,
    ApiKeysListResponse,
    CustomProviderActivateRequest,
    CustomProviderRole,
    CustomProviderSaveRequest,
    CustomProviderStatus,
    CustomProviderTestRequest,
    CustomProviderTestResponse,
    ProviderApiKeyStatus,
    SaveApiKeyRequest,
    TestApiKeyRequest,
    UserPreferencesResponse,
    UserPreferencesUpdateRequest,
)
from app.services.api_key_service import ApiKeyService
from app.services.crypto_service import EncryptionConfigurationError

router = APIRouter(prefix="/api/settings", tags=["User Settings"])


# ---------------- User Preferences (Theme) ----------------
@router.get("/preferences", response_model=UserPreferencesResponse)
def get_user_preferences(agent: AgentUser = Depends(get_required_agent)):
    pref = get_user_settings_db().get_preferences(agent.id)
    return UserPreferencesResponse(theme=pref.get("theme", "light"), updated_at=pref.get("updated_at"))


@router.put("/preferences", response_model=UserPreferencesResponse)
def update_user_preferences(
    payload: UserPreferencesUpdateRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    pref = get_user_settings_db().upsert_preferences(agent.id, payload.theme)
    return UserPreferencesResponse(theme=pref.get("theme", "light"), updated_at=pref.get("updated_at"))


# ---------------- Per-User API Keys (Sarvam AI & Google Gemini) ----------------
@router.get("/api-keys", response_model=ApiKeysListResponse)
def list_user_api_keys(agent: AgentUser = Depends(get_required_agent)):
    """Return ONLY safe masked status for the authenticated user's keys (never decrypted keys)."""
    return ApiKeyService().get_user_keys_status(agent.id)


@router.post("/api-keys/sarvam", response_model=ProviderApiKeyStatus)
def save_sarvam_api_key(
    payload: SaveApiKeyRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ApiKeyService().save_user_key(agent.id, "sarvam", payload.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EncryptionConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.post("/api-keys/gemini", response_model=ProviderApiKeyStatus)
def save_gemini_api_key(
    payload: SaveApiKeyRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ApiKeyService().save_user_key(agent.id, "gemini", payload.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EncryptionConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.post("/api-keys/sarvam/test", response_model=ApiKeyTestResponse)
def test_sarvam_api_key(
    payload: TestApiKeyRequest | None = None,
    agent: AgentUser = Depends(get_required_agent),
):
    return ApiKeyService().test_user_key(
        user_id=agent.id,
        provider="sarvam",
        candidate_key=payload.api_key if payload else None,
    )


@router.post("/api-keys/gemini/test", response_model=ApiKeyTestResponse)
def test_gemini_api_key(
    payload: TestApiKeyRequest | None = None,
    agent: AgentUser = Depends(get_required_agent),
):
    return ApiKeyService().test_user_key(
        user_id=agent.id,
        provider="gemini",
        candidate_key=payload.api_key if payload else None,
    )


@router.delete("/api-keys/sarvam", response_model=ProviderApiKeyStatus)
def delete_sarvam_api_key(agent: AgentUser = Depends(get_required_agent)):
    return ApiKeyService().delete_user_key(agent.id, "sarvam")


@router.delete("/api-keys/gemini", response_model=ProviderApiKeyStatus)
def delete_gemini_api_key(agent: AgentUser = Depends(get_required_agent)):
    return ApiKeyService().delete_user_key(agent.id, "gemini")


# ---------------- Per-User Custom Alternative Voice / LLM Providers ----------------
@router.post("/api-keys/custom/{role}", response_model=CustomProviderStatus)
def save_custom_provider(
    role: CustomProviderRole,
    payload: CustomProviderSaveRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ApiKeyService().save_custom_provider(
            user_id=agent.id,
            role=role,
            provider_name=payload.provider_name,
            raw_key=payload.api_key,
            base_url=payload.base_url,
            model_name=payload.model_name,
            is_active=payload.is_active,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EncryptionConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.post("/api-keys/custom/{role}/test", response_model=CustomProviderTestResponse)
def test_custom_provider(
    role: CustomProviderRole,
    payload: CustomProviderTestRequest | None = None,
    agent: AgentUser = Depends(get_required_agent),
):
    return ApiKeyService().test_custom_provider(
        user_id=agent.id,
        role=role,
        provider_name=payload.provider_name if payload else None,
        candidate_key=payload.api_key if payload else None,
        base_url=payload.base_url if payload else None,
        model_name=payload.model_name if payload else None,
    )


@router.put("/api-keys/custom/{role}/activate", response_model=CustomProviderStatus)
def toggle_custom_provider_active(
    role: CustomProviderRole,
    payload: CustomProviderActivateRequest,
    agent: AgentUser = Depends(get_required_agent),
):
    try:
        return ApiKeyService().set_custom_provider_active(agent.id, role, payload.is_active)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/api-keys/custom/{role}", response_model=CustomProviderStatus)
def delete_custom_provider(
    role: CustomProviderRole,
    agent: AgentUser = Depends(get_required_agent),
):
    return ApiKeyService().delete_custom_provider(agent.id, role)
