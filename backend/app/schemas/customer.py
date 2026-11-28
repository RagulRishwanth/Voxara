"""Customer Pydantic schemas."""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class CustomerBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=200)
    age: Optional[int] = Field(default=None, ge=0, le=120)
    location: Optional[str] = Field(default=None, max_length=200)
    family_size: Optional[int] = Field(default=None, ge=1, le=50)
    notes: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        return v

    @field_validator("phone", "email", "location", "notes", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            v = v.strip()
            return v if v else None
        return v


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=200)
    age: Optional[int] = Field(default=None, ge=0, le=120)
    location: Optional[str] = Field(default=None, max_length=200)
    family_size: Optional[int] = Field(default=None, ge=1, le=50)
    notes: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("phone", "email", "location", "notes", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: Optional[str]) -> Optional[str]:
        if isinstance(v, str):
            v = v.strip()
            return v if v else None
        return v


class CustomerResponse(CustomerBase):
    id: str
    agent_id: Optional[str] = None
    last_meeting_number: int = 0
    created_at: str
    updated_at: str
    meetings_count: int = 0
    reports_count: int = 0
    first_meeting_date: Optional[str] = None
    last_meeting_date: Optional[str] = None
    latest_intent: Optional[str] = None
