"""
Reviewer Contract.
Reviewer validates STRUCTURE and COHERENCE, NOT truth.
Never claims "deterministically valid".
Always reports limitations.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, field_validator


class CoherenceCheck(BaseModel):
    """Structural coherence checks (boolean, deterministic)."""

    analyst_risks_match_taskfact_count: bool
    """Are all risk.task_id present in source TaskCanonical[]?"""

    batch_summary_sums_match_taskfact_length: bool
    """Do BatchSummary counts add up to total_tasks?"""

    no_undefined_task_ids: bool
    """All referenced task_ids exist in source?"""

    no_duplicate_risks: bool
    """No task_id appears twice in risks list?"""

    recommendation_task_ids_valid: bool
    """All task_ids in recommendations exist in source?"""


class IncoherenceDetail(BaseModel):
    """Specific coherence failure details."""

    missing_task_ids: list[str] = []
    """Task IDs in risks but not in source"""

    undefined_task_ids: list[str] = []
    """Task IDs referenced but not defined"""

    count_mismatches: list[str] = []
    """Descriptions: 'BatchSummary.total_tasks (14) != sum(status_counts) (13)'"""

    duplicate_task_ids: list[str] = []
    """Task IDs that appear multiple times in risks"""

    completed_task_recommendations: list[str] = []
    """Task IDs with status=Completada but still recommended for action"""


class ReviewerOutput(BaseModel):
    """
    Reviewer output: Coherence check only.
    ✗ NOT "deterministically valid"
    ✓ "COHERENT" or "INCOHERENT"
    ✓ Always report limitations
    """

    status: str  # "COHERENT" or "INCOHERENT"

    coherence_check: CoherenceCheck

    incoherence_details: IncoherenceDetail

    # Confidence in structural validation (not truth):
    confidence: str  # "HIGH", "MEDIUM", "LOW"

    # MUST report limitations:
    limitations: str

    # Optional reviewer notes:
    notes: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status_enum(cls, v):
        if v not in ["COHERENT", "INCOHERENT"]:
            raise ValueError("Status must be COHERENT or INCOHERENT")
        return v

    @field_validator("confidence")
    @classmethod
    def validate_confidence_enum(cls, v):
        if v not in ["HIGH", "MEDIUM", "LOW"]:
            raise ValueError("Confidence must be HIGH, MEDIUM, or LOW")
        return v

    @field_validator("limitations")
    @classmethod
    def validate_limitations_present(cls, v):
        if not v or len(v) < 10:
            raise ValueError("Limitations must be documented")
        return v

    class Config:
        frozen = True


# ============================================================
# REVIEWER OUTPUT EXAMPLE (CORRECT)
# ============================================================

REVIEWER_OUTPUT_CORRECT = ReviewerOutput(
    status="COHERENT",
    coherence_check=CoherenceCheck(
        analyst_risks_match_taskfact_count=True,
        batch_summary_sums_match_taskfact_length=True,
        no_undefined_task_ids=True,
        no_duplicate_risks=True,
        recommendation_task_ids_valid=True,
    ),
    incoherence_details=IncoherenceDetail(
        missing_task_ids=[],
        undefined_task_ids=[],
        count_mismatches=[],
        duplicate_task_ids=[],
        completed_task_recommendations=[],
    ),
    confidence="HIGH",
    limitations=(
        "Reviewer validates structural coherence and consistency between TaskCanonical[], "
        "BatchSummary, and analyst output. Reviewer does NOT validate temporal calculations "
        "(handled by BatchSummary pre-calculation), date interpretations, or numeric accuracy "
        "(handled by Post-Validator). Reviewer does not verify prose rationale factuality."
    ),
    notes="All structural checks passed. Proceed to Post-Validator for deterministic integrity.",
)


# ============================================================
# REVIEWER OUTPUT EXAMPLE (INCOHERENT - INVALID REFS)
# ============================================================

REVIEWER_OUTPUT_INCOHERENT_INVALID_TASK_ID = ReviewerOutput(
    status="INCOHERENT",
    coherence_check=CoherenceCheck(
        analyst_risks_match_taskfact_count=False,  # T-99 does not exist
        batch_summary_sums_match_taskfact_length=True,
        no_undefined_task_ids=False,
        no_duplicate_risks=True,
        recommendation_task_ids_valid=False,
    ),
    incoherence_details=IncoherenceDetail(
        missing_task_ids=["T-99"],  # Analyst mentioned T-99 but it doesn't exist
        undefined_task_ids=["T-99"],
        count_mismatches=[],
        duplicate_task_ids=[],
        completed_task_recommendations=["T-13"],  # T-13 is Completada but recommended for action
    ),
    confidence="HIGH",
    limitations=("Invalid task references detected. Structural integrity compromised."),
    notes="Analyst referenced non-existent task T-99. Recommendation includes completed task T-13.",
)


# ============================================================
# REVIEWER OUTPUT EXAMPLE (INCOHERENT - COUNT MISMATCH)
# ============================================================

REVIEWER_OUTPUT_INCOHERENT_COUNT_MISMATCH = ReviewerOutput(
    status="INCOHERENT",
    coherence_check=CoherenceCheck(
        analyst_risks_match_taskfact_count=True,
        batch_summary_sums_match_taskfact_length=False,  # Counts don't add up
        no_undefined_task_ids=True,
        no_duplicate_risks=True,
        recommendation_task_ids_valid=True,
    ),
    incoherence_details=IncoherenceDetail(
        missing_task_ids=[],
        undefined_task_ids=[],
        count_mismatches=[
            "BatchSummary.priority_counts.Media = 3, but 4 tasks have priority=Media (T-06, T-07, T-09, T-14)",
            "BatchSummary.status_counts (8+2+2+2=14) matches total, but active_tasks (12) + completed_tasks (2) = 14 ✓",
        ],
        duplicate_task_ids=[],
        completed_task_recommendations=[],
    ),
    confidence="HIGH",
    limitations="BatchSummary contains count inconsistencies. Must be regenerated by Core.",
)


# ============================================================
# ANTI-PATTERN: REVIEWER CLAIMING DETERMINISTIC VALIDITY
# ============================================================

REVIEWER_OUTPUT_INVALID_CLAIMS = ReviewerOutput(
    status="COHERENT",
    coherence_check=CoherenceCheck(
        analyst_risks_match_taskfact_count=True,
        batch_summary_sums_match_taskfact_length=True,
        no_undefined_task_ids=True,
        no_duplicate_risks=True,
        recommendation_task_ids_valid=True,
    ),
    incoherence_details=IncoherenceDetail(),
    confidence="HIGH",
    limitations=(
        "All facts validated against source. Analyst arithmetic verified. "  # ✗ WRONG: Reviewer didn't verify arithmetic
        "This output is DETERMINISTICALLY VALID."  # ✗ WRONG: Reviewer is probabilistic, not deterministic
    ),
    notes="Output approved for production use.",  # ✗ WRONG: Reviewer should not approve, only validate structure
)
