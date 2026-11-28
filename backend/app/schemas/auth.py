"""Authentication schemas."""

from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6)
    agency_name: Optional[str] = Field(default=None, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=30)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class AgentUser(BaseModel):
    id: str
    email: str
    full_name: str
    agency_name: Optional[str] = None
    phone: Optional[str] = None
    auth_mode: str = "dev"  # "supabase" or "dev"


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AgentUser
    message: Optional[str] = None
