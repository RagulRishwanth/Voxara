"""Meeting intelligence domain model."""

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class MeetingIntelligenceModel:
    id: str
    meeting_id: str
    structured_json: Dict[str, Any]
    agent_approved: bool = False
    approved_at: Optional[str] = None
    model_used: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
