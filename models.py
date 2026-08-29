"""Pydantic models used by the HITL workflow."""

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class AuditEntry(BaseModel):
    """A durable record of the agent's proposed action and final decision."""

    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    agent_id: str
    action: str
    confidence: float = Field(ge=0, le=1)
    reviewer_id: str
    decision: str
