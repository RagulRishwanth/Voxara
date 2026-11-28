"""Customer domain model."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class CustomerModel:
    id: str
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    age: Optional[int] = None
    location: Optional[str] = None
    family_size: Optional[int] = None
    notes: Optional[str] = None
    agent_id: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
