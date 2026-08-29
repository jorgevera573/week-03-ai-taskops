"""Draft output contracts for Gmail integration (no send operations)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class DraftRequest(BaseModel):
    """Request to create a draft (NOT send).

    Immutable contract. Never includes send/reply/forward operations.
    """

    subject: str = Field(..., min_length=1, description="Draft subject line")
    body: str = Field(..., min_length=1, description="Draft message body")
    to: list[str] = Field(default_factory=list, description="Recipients (v1: empty list)")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("subject", "body", mode="before")
    @classmethod
    def validate_non_empty(cls, v):
        """Subject and body must not be empty."""
        if not v or (isinstance(v, str) and not v.strip()):
            raise ValueError("Must be non-empty")
        return v

    @field_validator("to")
    @classmethod
    def validate_to_v1(cls, v):
        """V1: recipients must be empty."""
        if len(v) > 0:
            raise ValueError("V1: to list must be empty (no actual sending)")
        return v


class DraftArtifact(BaseModel):
    """Immutable draft artifact (post-create).

    Never includes send, sent_status, or any send operations.
    verified=false until get_draft confirms it exists.
    """

    draft_id: str = Field(..., min_length=1, description="Gmail draft ID (from create_draft)")
    subject: str = Field(..., min_length=1, description="Draft subject")
    body: str = Field(..., min_length=1, description="Draft body")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="When draft was created (timezone-aware)"
    )
    verified: bool = Field(default=False, description="Confirmed by get_draft")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("created_at", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v):
        """Reject naive timestamps."""
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp must be timezone-aware")
        return v


class DraftOutput(BaseModel):
    """Output of Report Builder → Gmail flow."""

    request: DraftRequest = Field(..., description="The draft request")
    artifact: Optional[DraftArtifact] = Field(default=None, description="Result after create_draft (optional)")

    model_config = {"frozen": True, "extra": "forbid"}
