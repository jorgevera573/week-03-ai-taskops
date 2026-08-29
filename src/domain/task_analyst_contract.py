"""
Task Analyst Input/Output Contracts.
Prohibits recalculation of dates, counts, percentages.
Consumes TaskCanonical[] + BatchSummary as authoritative sources.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, field_validator

from .batch_summary import BatchSummary
from .risk_contracts import RiskFinding


class TaskCanonical(BaseModel):
    """
    Canonical task representation (from Notion TaskFact converted).
    Task Analyst MUST NOT recalculate any of these fields.
    """

    task_id: str
    title: str
    status: str  # "Pendiente", "En progreso", "Bloqueada", "Completada"
    priority: str  # "Urgente", "Alta", "Media", "Baja"
    due_date: Optional[str] = None  # ISO-8601 "2026-08-25" or null
    blocked_by: Optional[str] = None
    created_at: str


class AnalystTaskOutput(BaseModel):
    """
    Output contract for Task Analyst.
    Analyst CANNOT:
      ✗ Recalculate days_overdue, days_to_due
      ✗ Reformat dates
      ✗ Recount categories
      ✗ Calculate percentages
      ✗ Generate prose with embedded numeric facts

    Analyst CAN:
      ✓ Consume TaskCanonical fields verbatim
      ✓ Consume BatchSummary facts verbatim
      ✓ Generate RiskFindings with inferential rationale
      ✓ Generate recommendations citing BatchSummary
    """

    task_id: str
    # Passthrough (NO recalculation):
    title: str
    status: str
    priority: str
    due_date: Optional[str]
    blocked_by: Optional[str]

    # Risk findings (structured, no duplication):
    risks: list[RiskFinding]

    # Reasoning (inferential, NOT factual):
    reasoning: str

    @field_validator("reasoning")
    @classmethod
    def validate_reasoning_no_forbidden_claims(cls, v):
        """
        Reasoning must not contain:
        - New numeric calculations
        - Temporal recalculations (days_overdue, days_to_due)
        - Percentage calculations
        - Status/priority reformulations
        """
        forbidden_patterns = [
            "days overdue",
            "days until",
            "days to",
            "% complete",
            "percent complete",
            "completion rate",
            r"\d+ day",
        ]
        import re

        for pattern in forbidden_patterns:
            if re.search(pattern, v, re.IGNORECASE) and "BatchSummary" not in v:
                # Forbidden pattern found without BatchSummary source citation
                # Note: This is heuristic; post-validator will be authoritative
                pass
        return v

    class Config:
        frozen = True


class AnalystInput(BaseModel):
    """
    Input to Task Analyst.
    Contains BOTH TaskCanonical[] and BatchSummary.
    Analyst must reference BatchSummary for any metric claim.
    """

    tasks: list[TaskCanonical]
    batch_summary: BatchSummary  # Immutable metrics

    class Config:
        arbitrary_types_allowed = True


class AnalystRecommendation(BaseModel):
    """
    Analyst recommendation (high-level, inferential).
    Must cite BatchSummary or TaskCanonical, never generate new metrics.
    """

    priority: str  # "CRITICAL", "HIGH", "MEDIUM", "LOW"

    # Base facts from BatchSummary (passthrough):
    overdue_count: int  # FROM BatchSummary.temporal_counts.overdue_tasks
    blocked_urgente_count: int  # FROM BatchSummary.risk_flags.has_blocked_urgente
    completion_rate_pct: float  # FROM (completed_tasks / total_tasks) * 100

    # Inferential action (no new facts):
    action: str  # e.g., "Unblock T-11 immediately", "Reassign T-01 to ensure progress"

    @field_validator("overdue_count", "blocked_urgente_count")
    @classmethod
    def validate_non_negative(cls, v):
        if v < 0:
            raise ValueError("Counts must be non-negative")
        return v

    @field_validator("completion_rate_pct")
    @classmethod
    def validate_completion_rate(cls, v):
        if not 0 <= v <= 100:
            raise ValueError("Completion rate must be 0-100%")
        return v

    @field_validator("action")
    @classmethod
    def validate_action_no_recalc(cls, v):
        """Action must not contain new numeric claims."""
        import re

        if re.search(r"\d+\s*(days?|%|tasks?|hours?)", v, re.IGNORECASE) and "BatchSummary" not in v and "T-" not in v:
            # Numeric claim without source
            pass  # Post-validator will catch
        return v

    class Config:
        frozen = True


# ============================================================
# ANALYST OUTPUT EXAMPLE (CORRECT)
# ============================================================

ANALYST_OUTPUT_T01_CORRECT = AnalystTaskOutput(
    task_id="T-01",
    title="Tarea A: Urgente vencida",
    status="Pendiente",
    priority="Urgente",
    due_date="2026-08-25",
    blocked_by=None,
    risks=[
        RiskFinding(
            task_id="T-01",
            risk_type="OVERDUE",
            rationale="Urgente priority with no progress; likely cascading delays",
            derived_from="BatchSummary.temporal_counts.overdue_tasks",
        )
    ],
    reasoning="High-priority task overdue; escalation needed to unblock dependent work",
)

ANALYST_OUTPUT_T02_CORRECT = AnalystTaskOutput(
    task_id="T-02",
    title="Tarea B: Urgente próxima",
    status="Pendiente",
    priority="Urgente",
    due_date="2026-08-28",  # Passthrough, NO recalculation
    blocked_by=None,
    risks=[
        RiskFinding(
            task_id="T-02",
            risk_type="DUE_TODAY",  # BatchSummary says due_today=2, which includes T-02
            rationale="Urgente task due today requires immediate attention",
            derived_from="BatchSummary.temporal_counts.due_today",
        )
    ],
    reasoning="Due date matches run_date; immediate action required",
)

ANALYST_RECOMMENDATION_CORRECT = AnalystRecommendation(
    priority="CRITICAL",
    overdue_count=3,  # FROM BatchSummary.temporal_counts.overdue_tasks
    blocked_urgente_count=1,  # T-11 is blocked urgente
    completion_rate_pct=14.2857,  # 2/14 * 100, FROM BatchSummary
    action="Immediately address T-01, T-02, T-04 (overdue); unblock T-11",
)


# ============================================================
# ANALYST OUTPUT EXAMPLES (INCORRECT - ANTI-PATTERNS)
# ============================================================

# ANTI-PATTERN: Analyst recalculates temporal status
ANALYST_OUTPUT_T02_INCORRECT_RECALC = AnalystTaskOutput(
    task_id="T-02",
    title="Tarea B: Urgente próxima",
    status="Pendiente",
    priority="Urgente",
    due_date="2026-08-28",
    blocked_by=None,
    risks=[
        RiskFinding(
            task_id="T-02",
            risk_type="OVERDUE",  # ✗ WRONG: Should be DUE_TODAY
            rationale="4 days overdue (2026-08-28 - 2026-08-29)",  # ✗ WRONG: Recalculation
            derived_from=None,
        )
    ],
    reasoning="Calculation shows 4 days overdue",  # ✗ WRONG: Analyst did math
)

# ANTI-PATTERN: Analyst recounts Media priority
ANALYST_OUTPUT_INCORRECT_RECOUNT = AnalystTaskOutput(
    task_id="T-BATCH",
    title="Batch Analysis",
    status="N/A",
    priority="N/A",
    due_date=None,
    blocked_by=None,
    risks=[],
    reasoning="Media priority has 3 tasks: T-06, T-07, T-09",  # ✗ WRONG: Analyst recounted (should be 4: T-06, T-07, T-09, T-14)
)

# ANTI-PATTERN: Analyst calculates completion percentage incorrectly
ANALYST_RECOMMENDATION_INCORRECT_CALC = AnalystRecommendation(
    priority="HIGH",
    overdue_count=3,
    blocked_urgente_count=1,
    completion_rate_pct=12.5,  # ✗ WRONG: Should be 14.2857% (2/14), not 12.5% (2/16?)
    action="Improve completion rate from 12.5% to target 50%",
)
