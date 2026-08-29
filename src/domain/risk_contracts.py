"""Risk Finding contracts for Task Analyst output.

Replaces free-form risks: list[str] with structured RiskFinding[].
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RiskType(str, Enum):
    """Enumerated risk types (no free-form prose)."""

    OVERDUE = "OVERDUE"
    DUE_TODAY = "DUE_TODAY"
    DUE_SOON = "DUE_SOON"
    BLOCKED = "BLOCKED"
    COMPLETION_GAP = "COMPLETION_GAP"
    INFERENCE = "INFERENCE"


class RiskFinding(BaseModel):
    """Minimal risk contract: task_id + type + rationale only.

    ✗ FORBIDDEN: status, priority, due_date, days_to_due, completion_rate
    ✓ ALLOWED: task_id, risk_type (enum), rationale (WHY, not WHAT)

    Immutable.
    """

    task_id: str = Field(..., min_length=1, description="Reference to TaskCanonical.task_id")
    risk_type: RiskType = Field(..., description="Enumerated risk type")
    rationale: str = Field(..., min_length=1, description="Inferential WHY (no new facts)")

    # Optional: Reference to source for traceability
    derived_from: Optional[str] = Field(
        None, description="Source reference (e.g. 'BatchSummary.temporal_counts.overdue_tasks')"
    )

    model_config = {"frozen": True, "extra": "forbid"}
