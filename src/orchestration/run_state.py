"""Operational state for orchestrator runs (NOT a domain contract)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4


class FinalStatus(str, Enum):
    """Orchestrator final states."""

    READY_FOR_DRAFT = "READY_FOR_DRAFT"
    STOP_ANALYST_FAILURE = "STOP_ANALYST_FAILURE"
    STOP_REVIEW_FAILURE = "STOP_REVIEW_FAILURE"
    STOP_POST_VALIDATION = "STOP_POST_VALIDATION"
    STOP_ITERATION_LIMIT = "STOP_ITERATION_LIMIT"
    STOP_HANDOFF_LIMIT = "STOP_HANDOFF_LIMIT"


@dataclass
class OrchestratorConfig:
    """Configurable limits for orchestration."""

    max_iterations: int = 3
    max_handoffs: int = 10


@dataclass
class RunState:
    """Minimal operational state tracking (NOT a domain contract)."""

    run_id: UUID = field(default_factory=uuid4)
    run_timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    canonical_count: int = 0

    analyst_status: str = "PENDING"  # PENDING | SUCCESS | FAILURE
    analysis_id: Optional[UUID] = None

    reviewer_status: str = "PENDING"  # PENDING | SUCCESS | FAILURE
    review_id: Optional[UUID] = None

    post_validation_status: str = "PENDING"  # PENDING | SUCCESS | FAILURE
    draft_allowed: Optional[bool] = None

    handoff_count: int = 0
    iteration_count: int = 0
    final_status: str = "RUNNING"
    errors: list[str] = field(default_factory=list)

    def add_error(self, error: str) -> None:
        """Log error without raising."""
        self.errors.append(error)

    def is_terminal(self) -> bool:
        """Check if run has reached terminal state."""
        return self.final_status != "RUNNING"
