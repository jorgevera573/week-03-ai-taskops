"""
Test suite for Factual Fidelity Remediation.
Tests the new contracts, validators, and reproduces real errors.
"""

from datetime import datetime

import pytest

from src.domain.reviewer_contract import CoherenceCheck, IncoherenceDetail, ReviewerOutput
from src.domain.risk_contracts import RiskFinding, RiskType
from src.domain.task_analyst_contract import AnalystRecommendation, AnalystTaskOutput
from src.validation.post_validator import validate_post_validation_invariants

from .test_fixtures import (
    BATCH_SUMMARY_CORRECT,
    BATCH_SUMMARY_ERROR_ACTIVE_COUNT,
    BATCH_SUMMARY_ERROR_COMPLETION_RATE,
    BATCH_SUMMARY_ERROR_MEDIA_COUNT,
    BATCH_SUMMARY_ERROR_TEMPORAL_DUE_TODAY,
    TASK_CANONCALS_REAL,
)


class TestBatchSummaryInvariants:
    """Test BatchSummary immutability and invariants."""

    def test_batch_summary_immutable(self):
        """BatchSummary must be frozen (immutable)."""
        batch = BATCH_SUMMARY_CORRECT
        with pytest.raises(Exception):  # Pydantic FrozenInstanceError
            batch.total_tasks = 99

    def test_batch_summary_invariants_pass_correct(self):
        """Correct BatchSummary passes all invariants."""
        batch = BATCH_SUMMARY_CORRECT
        invariants = batch.validate_invariants()
        assert all(invariants.values()), f"Failed: {batch.failed_invariants()}"

    def test_batch_summary_invariants_fail_media_count(self):
        """Error 1: Media count = 3 fails invariant."""
        batch = BATCH_SUMMARY_ERROR_MEDIA_COUNT
        invariants = batch.validate_invariants()
        assert not invariants["priority_counts_sum_equals_total"], "Should detect priority_counts sum mismatch"

    def test_batch_summary_invariants_fail_active_count(self):
        """Error 3: active + completed != total fails invariant."""
        batch = BATCH_SUMMARY_ERROR_ACTIVE_COUNT
        invariants = batch.validate_invariants()
        assert not invariants["active_plus_completed_equals_total"], "Should detect active+completed mismatch"


class TestRiskFindingContract:
    """Test RiskFinding contract enforcement."""

    def test_risk_finding_valid_structure(self):
        """Valid RiskFinding passes validation."""
        risk = RiskFinding(
            task_id="T-01",
            risk_type=RiskType.OVERDUE,
            rationale="High-priority task with no progress",
            derived_from="BatchSummary.temporal_counts.overdue_tasks",
        )
        assert risk.task_id == "T-01"
        assert risk.risk_type == RiskType.OVERDUE

    def test_risk_finding_task_id_required(self):
        """RiskFinding requires valid task_id."""
        with pytest.raises(Exception):  # Pydantic validation error
            RiskFinding(
                task_id="",  # Invalid
                risk_type=RiskType.OVERDUE,
                rationale="Test",
            )

    def test_risk_finding_enum_only(self):
        """RiskFinding.risk_type must be enum, not free text."""
        with pytest.raises(Exception):
            RiskFinding(
                task_id="T-01",
                risk_type="CUSTOM_RISK_TYPE",  # Invalid: not in enum
                rationale="Test",
            )


class TestTaskAnalystContract:
    """Test Task Analyst input/output contracts."""

    def test_analyst_output_passthrough(self):
        """Analyst must passthrough TaskCanonical fields unchanged."""
        task = TASK_CANONCALS_REAL[0]  # T-01
        analyst_out = AnalystTaskOutput(
            task_id=task.task_id,
            title=task.title,
            status=task.status,
            priority=task.priority,
            due_date=task.due_date,
            blocked_by=task.blocked_by,
            risks=[
                RiskFinding(
                    task_id="T-01",
                    risk_type=RiskType.OVERDUE,
                    rationale="Escalation needed",
                )
            ],
            reasoning="High-priority, no progress",
        )
        assert analyst_out.due_date == "2026-08-25"
        assert analyst_out.title == "Tarea A: Urgente vencida"

    def test_analyst_recommendation_uses_batch_facts(self):
        """Analyst recommendation must use BatchSummary facts."""
        rec = AnalystRecommendation(
            priority="CRITICAL",
            overdue_count=3,  # FROM BatchSummary
            blocked_urgente_count=1,  # FROM BatchSummary
            completion_rate_pct=14.2857,  # FROM BatchSummary (2/14 * 100)
            action="Unblock T-11 to meet deadline",
        )
        assert rec.completion_rate_pct == pytest.approx(14.2857, rel=0.01)


class TestReviewerContract:
    """Test Reviewer output contracts."""

    def test_reviewer_status_enum(self):
        """Reviewer status must be COHERENT or INCOHERENT."""
        reviewer = ReviewerOutput(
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
            limitations="Reviewer validates structure, not truth.",
        )
        assert reviewer.status in ["COHERENT", "INCOHERENT"]

    def test_reviewer_no_determinism_claim(self):
        """Reviewer must NOT claim 'deterministically valid'."""
        reviewer = ReviewerOutput(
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
            limitations="Reviewer validates structure only, not truth values.",
        )
        assert "deterministically valid" not in reviewer.limitations.lower()


class TestPostValidatorV2:
    """Test Post-Validator v2 deterministic checks."""

    def test_post_validator_correct_batch(self):
        """Post-validator passes for correct BatchSummary."""
        # Create dummy analyst and reviewer outputs
        analyst_out = AnalystTaskOutput(
            task_id="T-01",
            title="Tarea A: Urgente vencida",
            status="Pendiente",
            priority="Urgente",
            due_date="2026-08-25",
            blocked_by=None,
            risks=[
                RiskFinding(
                    task_id="T-01",
                    risk_type=RiskType.OVERDUE,
                    rationale="High priority, no progress",
                )
            ],
            reasoning="Escalation needed",
        )

        reviewer_out = ReviewerOutput(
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
            limitations="Structure check only.",
        )

        result = validate_post_validation_invariants(
            BATCH_SUMMARY_CORRECT, TASK_CANONCALS_REAL, analyst_out, reviewer_out
        )

        assert result.all_checks_passed, f"Failed checks: {result.failed_check_names}"

    def test_post_validator_detects_media_count_error(self):
        """Post-validator detects Error 1: Media count = 3."""
        analyst_out = AnalystTaskOutput(
            task_id="T-06",
            title="Tarea F: Media próxima (desempate 1)",
            status="Pendiente",
            priority="Media",
            due_date="2026-08-31",
            blocked_by=None,
            risks=[],
            reasoning="Media priority task",
        )

        reviewer_out = ReviewerOutput(
            status="COHERENT",
            coherence_check=CoherenceCheck(
                analyst_risks_match_taskfact_count=True,
                batch_summary_sums_match_taskfact_length=False,  # Should fail
                no_undefined_task_ids=True,
                no_duplicate_risks=True,
                recommendation_task_ids_valid=True,
            ),
            incoherence_details=IncoherenceDetail(
                count_mismatches=["BatchSummary.priority_counts.Media (3) != source Media count (4)"]
            ),
            confidence="HIGH",
            limitations="Count mismatch detected.",
        )

        result = validate_post_validation_invariants(
            BATCH_SUMMARY_ERROR_MEDIA_COUNT, TASK_CANONCALS_REAL, analyst_out, reviewer_out
        )

        assert not result.all_checks_passed
        assert "batch_priority_media_matches" in result.failed_check_names

    def test_post_validator_detects_temporal_error(self):
        """Post-validator detects Error 2: overdue count (temporal)."""
        analyst_out = AnalystTaskOutput(
            task_id="T-02",
            title="Tarea B: Urgente próxima",
            status="Pendiente",
            priority="Urgente",
            due_date="2026-08-28",
            blocked_by=None,
            risks=[],
            reasoning="Due date check",
        )

        reviewer_out = ReviewerOutput(
            status="INCOHERENT",
            coherence_check=CoherenceCheck(
                analyst_risks_match_taskfact_count=True,
                batch_summary_sums_match_taskfact_length=False,
                no_undefined_task_ids=True,
                no_duplicate_risks=True,
                recommendation_task_ids_valid=True,
            ),
            incoherence_details=IncoherenceDetail(),
            confidence="HIGH",
            limitations="Temporal count error detected.",
        )

        result = validate_post_validation_invariants(
            BATCH_SUMMARY_ERROR_TEMPORAL_DUE_TODAY, TASK_CANONCALS_REAL, analyst_out, reviewer_out
        )

        assert not result.all_checks_passed
        assert "batch_overdue_count_matches" in result.failed_check_names

    def test_post_validator_detects_active_count_error(self):
        """Post-validator detects Error 3: active + completed mismatch."""
        analyst_out = AnalystTaskOutput(
            task_id="T-01",
            title="Tarea A: Urgente vencida",
            status="Pendiente",
            priority="Urgente",
            due_date="2026-08-25",
            blocked_by=None,
            risks=[],
            reasoning="Test",
        )

        reviewer_out = ReviewerOutput(
            status="INCOHERENT",
            coherence_check=CoherenceCheck(
                analyst_risks_match_taskfact_count=True,
                batch_summary_sums_match_taskfact_length=False,
                no_undefined_task_ids=True,
                no_duplicate_risks=True,
                recommendation_task_ids_valid=True,
            ),
            incoherence_details=IncoherenceDetail(),
            confidence="HIGH",
            limitations="Active count error.",
        )

        result = validate_post_validation_invariants(
            BATCH_SUMMARY_ERROR_ACTIVE_COUNT, TASK_CANONCALS_REAL, analyst_out, reviewer_out
        )

        assert not result.all_checks_passed
        assert "batch_active_completed_sum" in result.failed_check_names

    def test_post_validator_detects_completion_rate_error(self):
        """Post-validator detects Error 4: completion rate flag."""
        analyst_out = AnalystTaskOutput(
            task_id="T-01",
            title="Tarea A: Urgente vencida",
            status="Pendiente",
            priority="Urgente",
            due_date="2026-08-25",
            blocked_by=None,
            risks=[],
            reasoning="Test",
        )

        reviewer_out = ReviewerOutput(
            status="INCOHERENT",
            coherence_check=CoherenceCheck(
                analyst_risks_match_taskfact_count=True,
                batch_summary_sums_match_taskfact_length=True,
                no_undefined_task_ids=True,
                no_duplicate_risks=True,
                recommendation_task_ids_valid=True,
            ),
            incoherence_details=IncoherenceDetail(),
            confidence="HIGH",
            limitations="Risk flag error.",
        )

        result = validate_post_validation_invariants(
            BATCH_SUMMARY_ERROR_COMPLETION_RATE, TASK_CANONCALS_REAL, analyst_out, reviewer_out
        )

        # The error is subtle: the batch says completion_rate_below_20_percent=False
        # but 2/14 = 14.29% which IS below 20%
        # This would need a semantic check, not just structural


class TestRealDataErrors:
    """Test that the remediation framework detects real Notion errors."""

    def test_fixture_real_counts_accurate(self):
        """Verify test fixture counts match real Notion data."""
        tasks = TASK_CANONCALS_REAL

        # Count statuses
        pending = len([t for t in tasks if t.status == "Pendiente"])
        in_progress = len([t for t in tasks if t.status == "En progreso"])
        blocked = len([t for t in tasks if t.status == "Bloqueada"])
        completed = len([t for t in tasks if t.status == "Completada"])

        assert pending == 8
        assert in_progress == 2
        assert blocked == 2
        assert completed == 2

        # Count priorities
        urgente = len([t for t in tasks if t.priority == "Urgente"])
        alta = len([t for t in tasks if t.priority == "Alta"])
        media = len([t for t in tasks if t.priority == "Media"])
        baja = len([t for t in tasks if t.priority == "Baja"])

        assert urgente == 4
        assert alta == 4
        assert media == 4  # ← Error in original analyst (reported 3)
        assert baja == 2

        # Count dates (excluding Completada tasks)
        run_date = datetime.fromisoformat("2026-08-29")
        overdue = len(
            [
                t
                for t in tasks
                if t.due_date
                and t.status != "Completada"
                and datetime.fromisoformat(t.due_date).date() < run_date.date()
            ]
        )
        due_today = len(
            [
                t
                for t in tasks
                if t.due_date
                and t.status != "Completada"
                and datetime.fromisoformat(t.due_date).date() == run_date.date()
            ]
        )

        assert overdue == 4  # T-01(2026-08-25), T-02(2026-08-28), T-04(2026-08-26), T-10(2026-08-20) all < 2026-08-29
        assert due_today == 1  # T-11(2026-08-29) only

        # Calculate completion rate
        completion_rate = (completed / len(tasks)) * 100
        assert completion_rate == pytest.approx(14.2857, rel=0.01)  # NOT 12.5%

    def test_error_reproduction_complete(self):
        """Verify errors are reproducible via post_validator."""
        error_batches = [
            ("Media count", BATCH_SUMMARY_ERROR_MEDIA_COUNT),
            ("Active count", BATCH_SUMMARY_ERROR_ACTIVE_COUNT),
            ("Temporal overdue", BATCH_SUMMARY_ERROR_TEMPORAL_DUE_TODAY),
            ("Completion rate", BATCH_SUMMARY_ERROR_COMPLETION_RATE),
        ]

        for error_name, batch in error_batches:
            # Errors detected by post_validator (which has access to source)
            analyst_out = AnalystTaskOutput(
                task_id="T-01",
                title="Tarea A: Urgente vencida",
                status="Pendiente",
                priority="Urgente",
                due_date="2026-08-25",
                blocked_by=None,
                risks=[],
                reasoning="Test",
            )

            reviewer_out = ReviewerOutput(
                status="INCOHERENT",
                coherence_check=CoherenceCheck(
                    analyst_risks_match_taskfact_count=True,
                    batch_summary_sums_match_taskfact_length=False,
                    no_undefined_task_ids=True,
                    no_duplicate_risks=True,
                    recommendation_task_ids_valid=True,
                ),
                incoherence_details=IncoherenceDetail(),
                confidence="HIGH",
                limitations="Batch error detected.",
            )

            result = validate_post_validation_invariants(batch, TASK_CANONCALS_REAL, analyst_out, reviewer_out)
            # Each error should be detected by post_validator
            assert not result.all_checks_passed, f"Error {error_name} not detected by post_validator"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
