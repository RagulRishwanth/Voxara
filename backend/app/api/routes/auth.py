"""Authentication API routes."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_optional_agent
from app.config.settings import get_settings
from app.schemas.auth import AgentUser, AuthResponse, ForgotPasswordRequest, LoginRequest, RegisterRequest
from app.services.auth_service import AuthError, AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.get("/config")
def get_auth_config():
    settings = get_settings()
    return {
        "auth_mode": "supabase" if settings.supabase_auth_configured else "dev",
        "dev_demo_email": "agent@insurevoice.in" if not settings.supabase_auth_configured else None,
        "supabase_configured": settings.supabase_configured,
    }


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest):
    try:
        return AuthService().login(payload.email, payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    try:
        return AuthService().register(
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            agency_name=payload.agency_name,
            phone=payload.phone,
        )
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    try:
        msg = AuthService().forgot_password(payload.email)
        return {"message": msg}
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/me", response_model=AgentUser)
def get_me(agent: AgentUser | None = Depends(get_optional_agent)):
    if not agent:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.")
    return agent
