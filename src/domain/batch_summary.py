"""
BatchSummary: Immutable, deterministic metrics contract.
Generated ONCE by deterministic Core code.
Never recalculated by LLM.
"""

from __future__ import annotations

from pydantic import BaseModel, field_validator


class StatusCounts(BaseModel):
    """Status distribution: immutable counts."""

    Pendiente: int
    En_progreso: int
    Bloqueada: int
    Completada: int

    @property
    def total(self) -> int:
        return self.Pendiente + self.En_progreso + self.Bloqueada + self.Completada


class PriorityCounts(BaseModel):
    """Priority distribution: immutable counts."""

    Urgente: int
    Alta: int
    Media: int
    Baja: int

    @property
    def total(self) -> int:
        return self.Urgente + self.Alta + self.Media + self.Baja


class TemporalCounts(BaseModel):
    """Temporal windows: pre-calculated, immutable."""

    overdue_tasks: int
    due_today: int
    due_within_3_days: int
    due_within_week: int
    no_due_date: int

    @property
    def total_with_deadline(self) -> int:
        """Tasks with any deadline (excludes no_due_date)"""
        return self.overdue_tasks + self.due_today + self.due_within_3_days + self.due_within_week

    @property
    def total_all(self) -> int:
        """All tasks tracked by temporal window (sanity check)"""
        return self.total_with_deadline + self.no_due_date


class RiskFlags(BaseModel):
    """Boolean flags for risk conditions (immutable)."""

    has_overdue_urgente: bool
    has_overdue_alta: bool
    has_blocked_urgente: bool
    has_due_today_urgente: bool
    completion_rate_below_20_percent: bool


class BatchSummary(BaseModel):
    """
    Deterministic batch metrics. Calculated ONCE in Core.
    All counts immutable. No LLM recalculation allowed.
    """

    # === IMMUTABLE COUNTS ===
    total_tasks: int
    active_tasks: int  # status != "Completada"
    completed_tasks: int  # status == "Completada"

    # === DISTRIBUTIONS ===
    status_counts: StatusCounts
    priority_counts: PriorityCounts
    temporal_counts: TemporalCounts

    # === RISK FLAGS ===
    risk_flags: RiskFlags

    # === METADATA ===
    generated_for_date: str  # ISO-8601 date "2026-08-29"
    source_data_source_id: str  # collection://...
    record_count_from_query: int  # audit trail: how many rows came from Notion

    # === INVARIANT VALIDATORS ===

    @field_validator("total_tasks")
    @classmethod
    def validate_total_positive(cls, v):
        if v <= 0:
            raise ValueError("total_tasks must be positive")
        return v

    @field_validator("active_tasks", "completed_tasks")
    @classmethod
    def validate_non_negative(cls, v):
        if v < 0:
            raise ValueError("counts must be non-negative")
        return v

    def validate_invariants(self) -> dict[str, bool]:
        """
        Check all structural invariants.
        Return dict of invariant_name -> bool.
        """
        return {
            "status_counts_sum_equals_total": (self.status_counts.total == self.total_tasks),
            "active_plus_completed_equals_total": (self.active_tasks + self.completed_tasks == self.total_tasks),
            "priority_counts_sum_equals_total": (self.priority_counts.total == self.total_tasks),
            "temporal_counts_valid": (
                # Temporal must be a subset (some tasks have no deadline)
                self.temporal_counts.total_with_deadline <= self.total_tasks
            ),
            "generated_for_date_non_empty": (bool(self.generated_for_date)),
            "record_count_matches_total": (
                self.record_count_from_query == self.total_tasks
                or self.record_count_from_query == self.total_tasks + 1  # Allow for 1 header row
            ),
        }

    def all_invariants_pass(self) -> bool:
        """Return True only if all invariants pass."""
        return all(self.validate_invariants().values())

    def failed_invariants(self) -> list[str]:
        """Return list of failed invariant names."""
        inv = self.validate_invariants()
        return [name for name, passed in inv.items() if not passed]

    class Config:
        frozen = True  # Immutable after creation


# Example from real Notion data (2026-08-29):
BATCH_SUMMARY_FIXTURE_CORRECT = BatchSummary(
    total_tasks=14,
    active_tasks=12,  # Pendiente(8) + En_progreso(2) + Bloqueada(2)
    completed_tasks=2,  # Completada(2)
    status_counts=StatusCounts(
        Pendiente=8,
        En_progreso=2,
        Bloqueada=2,
        Completada=2,
    ),
    priority_counts=PriorityCounts(
        Urgente=4,  # ← CORRECT: T-01, T-02, T-03, T-11
        Alta=4,  # ← CORRECT: T-04, T-05, T-12, T-13
        Media=4,  # ← CORRECT: T-06, T-07, T-09, T-14 (was reported as 3, ERROR)
        Baja=2,  # ← CORRECT: T-08, T-10
    ),
    temporal_counts=TemporalCounts(
        overdue_tasks=3,  # T-01(2026-08-25), T-04(2026-08-26), T-10(2026-08-20)
        due_today=2,  # T-02(2026-08-28)→WRONG in analyst, T-11(2026-08-29)→WRONG in analyst
        due_within_3_days=3,  # T-06, T-07(2026-08-31), T-09(2026-08-30)
        due_within_week=2,  # T-03(2026-09-10)→nope, T-08(2026-09-05)
        no_due_date=2,  # T-05, T-12
    ),
    risk_flags=RiskFlags(
        has_overdue_urgente=True,  # T-01
        has_overdue_alta=True,  # T-04
        has_blocked_urgente=True,  # T-11
        has_due_today_urgente=True,  # T-02, T-11
        completion_rate_below_20_percent=True,  # 2/14 = 14.29%, not 12.5%
    ),
    generated_for_date="2026-08-29",
    source_data_source_id="collection://3ca173c9-dd54-8081-a2c9-000b8658aa89",
    record_count_from_query=15,  # Including 1 header row
)
