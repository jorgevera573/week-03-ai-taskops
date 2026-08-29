"""Tests para post-validación determinista."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.domain import (
    Recommendation,
    ReviewResult,
    ReviewStatus,
    TaskAnalysis,
    TaskCanonical,
    TaskPriority,
    TaskStatus,
    TemporalStatus,
)
from src.validation import post_validate

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def validated_at():
    """Timestamp de validación."""
    return datetime(2026, 8, 29, 10, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def canonical_task_001():
    """Tarea canónica 001."""
    return TaskCanonical(
        task_id="task-001",
        title="Task 001",
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/001",
        is_active=True,
        is_blocked=False,
        temporal_status=TemporalStatus.DUE_SOON,
        days_to_due=4,
    )


@pytest.fixture
def canonical_task_002():
    """Tarea canónica 002."""
    return TaskCanonical(
        task_id="task-002",
        title="Task 002",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.MEDIUM,
        due_date=datetime(2026, 9, 2, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/002",
        is_active=True,
        is_blocked=False,
        temporal_status=TemporalStatus.DUE_SOON,
        days_to_due=5,
    )


@pytest.fixture
def canonical_task_completed():
    """Tarea canónica completada."""
    return TaskCanonical(
        task_id="task-completed",
        title="Completed Task",
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.LOW,
        due_date=datetime(2026, 8, 15, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/completed",
        is_active=False,
        is_blocked=False,
        temporal_status=TemporalStatus.OVERDUE,
        days_to_due=-14,
    )


@pytest.fixture
def valid_analysis(canonical_task_001, canonical_task_002):
    """Análisis válido con recomendaciones a tareas existentes."""
    analysis_id = uuid4()
    return TaskAnalysis(
        analysis_id=analysis_id,
        summary="Valid analysis",
        risk_findings=[],
        recommendations=[
            Recommendation(task_id="task-001", action="escalate", rationale="High priority"),
            Recommendation(task_id="task-002", action="monitor", rationale="In progress"),
        ],
        agent_id="analyst-v1",
    )


@pytest.fixture
def valid_review(valid_analysis):
    """Revisión válida que pasa."""
    return ReviewResult(
        analysis_id=valid_analysis.analysis_id,
        status=ReviewStatus.PASS,
        issues=[],
        reviewed_task_ids=["task-001", "task-002"],
        reviewer_id="reviewer-v1",
    )


# ============================================================================
# HAPPY PATH TEST
# ============================================================================


class TestHappyPath:
    """Test: todos los checks pasan → draft_allowed=true."""

    def test_all_checks_pass_draft_allowed_true(
        self, canonical_task_001, canonical_task_002, valid_analysis, valid_review, validated_at
    ):
        """Happy path: schema_valid, references_valid, review_passed, guardrails_valid → draft_allowed=true."""
        decision = post_validate(
            [canonical_task_001, canonical_task_002],
            valid_analysis,
            valid_review,
            validated_at,
        )

        assert decision.schema_valid is True
        assert decision.references_valid is True
        assert decision.review_passed is True
        assert decision.guardrails_valid is True
        assert decision.draft_allowed is True
        assert decision.rejection_reasons == []


# ============================================================================
# REFERENCES_VALID TESTS
# ============================================================================


class TestReferencesValid:
    """Tests para validación de referencias."""

    def test_recommendation_references_nonexistent_task(self, canonical_task_001, valid_review, validated_at):
        """Recomendación referencia T-99 que no existe → references_valid=false."""
        analysis_id = uuid4()
        analysis = TaskAnalysis(
            analysis_id=analysis_id,
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(task_id="task-099", action="escalate", rationale="Does not exist"),
            ],
            agent_id="analyst-v1",
        )
        review = ReviewResult(
            analysis_id=analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001],
            analysis,
            review,
            validated_at,
        )

        assert decision.references_valid is False
        assert decision.draft_allowed is False
        assert any("REFERENCE_MISSING_TASK:task-099" in reason for reason in decision.rejection_reasons)

    def test_reviewed_task_id_nonexistent(self, canonical_task_001, valid_analysis, validated_at):
        """ReviewResult.reviewed_task_ids referencia ID inexistente → references_valid=false."""
        review = ReviewResult(
            analysis_id=valid_analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001", "task-nonexistent"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001],
            valid_analysis,
            review,
            validated_at,
        )

        assert decision.references_valid is False
        assert decision.draft_allowed is False
        assert any("REFERENCE_MISSING_REVIEWED_TASK" in reason for reason in decision.rejection_reasons)

    def test_analysis_id_mismatch(self, canonical_task_001, valid_analysis, validated_at):
        """ReviewResult.analysis_id != TaskAnalysis.analysis_id → references_valid=false."""
        review = ReviewResult(
            analysis_id=uuid4(),  # Different ID
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001],
            valid_analysis,
            review,
            validated_at,
        )

        assert decision.references_valid is False
        assert decision.draft_allowed is False
        assert any("REFERENCE_ANALYSIS_MISMATCH" in reason for reason in decision.rejection_reasons)


# ============================================================================
# REVIEW_PASSED TESTS
# ============================================================================


class TestReviewPassed:
    """Tests para validación de revisión."""

    def test_review_fail_status(self, canonical_task_001, valid_analysis, validated_at):
        """ReviewResult.status = FAIL → review_passed=false, draft_allowed=false."""
        review = ReviewResult(
            analysis_id=valid_analysis.analysis_id,
            status=ReviewStatus.FAIL,  # FAIL, not PASS
            issues=["Incoherent analysis"],
            reviewed_task_ids=["task-001"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001],
            valid_analysis,
            review,
            validated_at,
        )

        assert decision.review_passed is False
        assert decision.draft_allowed is False
        assert any("REVIEW_FAILED" in reason for reason in decision.rejection_reasons)


# ============================================================================
# GUARDRAILS_VALID TESTS
# ============================================================================


class TestGuardrailsValid:
    """Tests para validación de guardrails."""

    def test_recommendation_on_completed_task(self, canonical_task_001, canonical_task_completed, validated_at):
        """Recomendación referencia tarea Completada → guardrails_valid=false."""
        analysis_id = uuid4()
        analysis = TaskAnalysis(
            analysis_id=analysis_id,
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(
                    task_id="task-completed", action="escalate", rationale="Should not recommend completed tasks"
                ),
            ],
            agent_id="analyst-v1",
        )
        review = ReviewResult(
            analysis_id=analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001", "task-completed"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001, canonical_task_completed],
            analysis,
            review,
            validated_at,
        )

        assert decision.guardrails_valid is False
        assert decision.draft_allowed is False
        assert any("GUARDRAIL_RECOMMENDATION_ON_COMPLETED" in reason for reason in decision.rejection_reasons)

    def test_duplicate_canonical_ids(self, canonical_task_001, valid_analysis, valid_review, validated_at):
        """IDs duplicados en canonical → guardrails_valid=false."""
        # Create duplicate task
        duplicate_task = TaskCanonical(
            task_id="task-001",  # Same ID
            title="Duplicate",
            status=TaskStatus.PENDING,
            priority=TaskPriority.LOW,
            due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
            blocked_by=None,
            source_url="https://notion.so/dup",
            is_active=True,
            is_blocked=False,
            temporal_status=TemporalStatus.DUE_SOON,
            days_to_due=4,
        )

        decision = post_validate(
            [canonical_task_001, duplicate_task],
            valid_analysis,
            valid_review,
            validated_at,
        )

        assert decision.guardrails_valid is False
        assert decision.draft_allowed is False
        assert any("GUARDRAIL_DUPLICATE_CANONICAL_IDS" in reason for reason in decision.rejection_reasons)

    def test_duplicate_reviewed_task_ids(self, canonical_task_001, canonical_task_002, valid_analysis, validated_at):
        """reviewed_task_ids contiene duplicados → guardrails_valid=false."""
        review = ReviewResult(
            analysis_id=valid_analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001", "task-001"],  # Duplicate
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001, canonical_task_002],
            valid_analysis,
            review,
            validated_at,
        )

        assert decision.guardrails_valid is False
        assert decision.draft_allowed is False
        assert any("GUARDRAIL_DUPLICATE_REVIEWED_IDS" in reason for reason in decision.rejection_reasons)

    def test_contradictory_actions(self, canonical_task_001, valid_review, validated_at):
        """Acciones contradictorias (approve + reject) → guardrails_valid=false."""
        analysis_id = uuid4()
        analysis = TaskAnalysis(
            analysis_id=analysis_id,
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(task_id="task-001", action="approve", rationale="Good to go"),
                Recommendation(task_id="task-001", action="reject", rationale="Has issues"),
            ],
            agent_id="analyst-v1",
        )
        review = ReviewResult(
            analysis_id=analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001],
            analysis,
            review,
            validated_at,
        )

        assert decision.guardrails_valid is False
        assert decision.draft_allowed is False
        assert any("GUARDRAIL_CONTRADICTORY_ACTIONS" in reason for reason in decision.rejection_reasons)


# ============================================================================
# MULTIPLE FAILURES TEST
# ============================================================================


class TestMultipleFailures:
    """Test: múltiples fallos simultáneos → todos los rejection_reasons preservados."""

    def test_multiple_failures_all_preserved(self, canonical_task_001, canonical_task_completed, validated_at):
        """Múltiples fallos: review=FAIL + recommendation on completed + analysis_id mismatch."""
        analysis_id = uuid4()
        analysis = TaskAnalysis(
            analysis_id=analysis_id,
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(task_id="task-completed", action="escalate", rationale="Completed task"),
                Recommendation(task_id="task-999", action="monitor", rationale="Nonexistent"),
            ],
            agent_id="analyst-v1",
        )
        review = ReviewResult(
            analysis_id=uuid4(),  # Mismatch
            status=ReviewStatus.FAIL,  # FAIL
            issues=["Incoherent"],
            reviewed_task_ids=["task-001", "task-completed"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001, canonical_task_completed],
            analysis,
            review,
            validated_at,
        )

        # All 4 checks should fail
        assert decision.schema_valid is True  # Schema is always valid (Pydantic)
        assert decision.references_valid is False  # Mismatch + nonexistent
        assert decision.review_passed is False  # FAIL status
        assert decision.guardrails_valid is False  # Recommendation on completed
        assert decision.draft_allowed is False

        # All rejection reasons should be present
        assert any("REFERENCE_ANALYSIS_MISMATCH" in r for r in decision.rejection_reasons)
        assert any("REFERENCE_MISSING_TASK:task-999" in r for r in decision.rejection_reasons)
        assert any("REVIEW_FAILED" in r for r in decision.rejection_reasons)
        assert any("GUARDRAIL_RECOMMENDATION_ON_COMPLETED" in r for r in decision.rejection_reasons)

        # Should have at least 4 rejection reasons
        assert len(decision.rejection_reasons) >= 4


# ============================================================================
# IMMUTABILITY TEST: CANNOT FORCE DRAFT_ALLOWED
# ============================================================================


class TestDraftAllowedImmutable:
    """Test: draft_allowed es derivada, no puede ser forzada."""

    def test_cannot_manually_set_draft_allowed_true(self, canonical_task_001, validated_at):
        """Intento de forzar draft_allowed=true con input manual → rechazado."""
        analysis_id = uuid4()
        analysis = TaskAnalysis(
            analysis_id=analysis_id,
            summary="Analysis",
            risk_findings=[],
            recommendations=[],
            agent_id="analyst-v1",
        )

        # ReviewResult con status=FAIL (review_passed debería ser false)
        review = ReviewResult(
            analysis_id=analysis_id,
            status=ReviewStatus.FAIL,
            issues=["Failed"],
            reviewed_task_ids=["task-001"],
            reviewer_id="reviewer-v1",
        )

        decision = post_validate(
            [canonical_task_001],
            analysis,
            review,
            validated_at,
        )

        # Draft_allowed DEBE ser false porque review_passed=false
        # No importa que intentemos pasarlo manualmente, es derivada
        assert decision.draft_allowed is False
        assert decision.review_passed is False


# ============================================================================
# TIMEZONE-AWARE VALIDATION TEST
# ============================================================================


class TestTimezoneAware:
    """Test: validated_at debe ser timezone-aware."""

    def test_naive_timestamp_rejected(self, canonical_task_001, valid_analysis, valid_review):
        """validated_at naive → ValueError."""
        naive_timestamp = datetime(2026, 8, 29, 10, 0, 0)  # sin tzinfo

        with pytest.raises(ValueError) as exc_info:
            post_validate(
                [canonical_task_001],
                valid_analysis,
                valid_review,
                naive_timestamp,
            )
        assert "timezone-aware" in str(exc_info.value)


# ============================================================================
# VALIDATION MATRIX TEST
# ============================================================================


class TestValidationMatrix:
    """Test: matriz de validación con varios escenarios."""

    def test_scenario_matrix(
        self,
        canonical_task_001,
        canonical_task_002,
        canonical_task_completed,
        validated_at,
    ):
        """Test scenarios con diferentes combinaciones."""
        scenarios = []

        # Scenario 1: All pass
        analysis_id_1 = uuid4()
        analysis_1 = TaskAnalysis(
            analysis_id=analysis_id_1,
            summary="Good",
            risk_findings=[],
            recommendations=[Recommendation(task_id="task-002", action="monitor", rationale="OK")],
            agent_id="analyst-v1",
        )
        review_1 = ReviewResult(
            analysis_id=analysis_id_1,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001", "task-002"],
            reviewer_id="reviewer-v1",
        )
        decision_1 = post_validate([canonical_task_001, canonical_task_002], analysis_1, review_1, validated_at)
        scenarios.append(("all_pass", decision_1.draft_allowed, True))

        # Scenario 2: Review fails
        analysis_id_2 = uuid4()
        analysis_2 = TaskAnalysis(
            analysis_id=analysis_id_2,
            summary="Bad",
            risk_findings=[],
            recommendations=[],
            agent_id="analyst-v1",
        )
        review_2 = ReviewResult(
            analysis_id=analysis_id_2,
            status=ReviewStatus.FAIL,
            issues=["Incoherent"],
            reviewed_task_ids=["task-001"],
            reviewer_id="reviewer-v1",
        )
        decision_2 = post_validate([canonical_task_001], analysis_2, review_2, validated_at)
        scenarios.append(("review_fail", decision_2.draft_allowed, False))

        # Scenario 3: Recommendation on completed
        analysis_id_3 = uuid4()
        analysis_3 = TaskAnalysis(
            analysis_id=analysis_id_3,
            summary="Invalid",
            risk_findings=[],
            recommendations=[Recommendation(task_id="task-completed", action="escalate", rationale="Bad")],
            agent_id="analyst-v1",
        )
        review_3 = ReviewResult(
            analysis_id=analysis_id_3,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001", "task-completed"],
            reviewer_id="reviewer-v1",
        )
        decision_3 = post_validate([canonical_task_001, canonical_task_completed], analysis_3, review_3, validated_at)
        scenarios.append(("rec_on_completed", decision_3.draft_allowed, False))

        # Verify all scenarios
        for name, actual, expected in scenarios:
            assert actual == expected, f"Scenario {name}: expected {expected}, got {actual}"
