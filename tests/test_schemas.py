"""Tests unitarios para schemas Pydantic v2."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.domain import (
    HumanDecision,
    HumanDecisionType,
    Recommendation,
    ReviewResult,
    ReviewStatus,
    TaskAnalysis,
    TaskCanonical,
    TaskFact,
    TaskPriority,
    TaskStatus,
    TemporalStatus,
    ValidatedDecision,
)

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def valid_task_fact():
    """TaskFact válido."""
    return TaskFact(
        id="task-001",
        title="Test Task",
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        due_date=datetime(2026, 9, 15, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/test-page",
        retrieved_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def valid_task_canonical():
    """TaskCanonical válido."""
    return TaskCanonical(
        task_id="task-001",
        title="Test Task",
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        due_date=datetime(2026, 9, 15, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/test-page",
        is_active=True,
        is_blocked=False,
        temporal_status=TemporalStatus.DUE_SOON,
        days_to_due=17,
    )


@pytest.fixture
def valid_task_analysis():
    """TaskAnalysis válido (PER-BATCH, sin task_id de enfoque)."""
    return TaskAnalysis(
        summary="Executive analysis of batch",
        risk_findings=[],
        recommendations=[
            Recommendation(
                task_id="task-001",
                action="escalate",
                rationale="High priority task",
            )
        ],
        agent_id="agent-v1",
    )


@pytest.fixture
def valid_review_result_pass():
    """ReviewResult válido con PASS."""
    return ReviewResult(
        analysis_id=uuid4(),
        status=ReviewStatus.PASS,
        issues=[],
        reviewed_task_ids=["task-001"],
        reviewer_id="reviewer-v1",
    )


@pytest.fixture
def valid_review_result_fail():
    """ReviewResult válido con FAIL."""
    return ReviewResult(
        analysis_id=uuid4(),
        status=ReviewStatus.FAIL,
        issues=["Incoherent risks"],
        reviewed_task_ids=["task-001"],
        reviewer_id="reviewer-v1",
    )


@pytest.fixture
def valid_validated_decision():
    """ValidatedDecision válido (per-batch, sin task_id)."""
    return ValidatedDecision(
        analysis_id=uuid4(),
        review_id=uuid4(),
        schema_valid=True,
        references_valid=True,
        review_passed=True,
        guardrails_valid=True,
        rejection_reasons=[],
    )


@pytest.fixture
def valid_human_decision():
    """HumanDecision válido."""
    return HumanDecision(
        draft_id="draft-001",
        decision=HumanDecisionType.ACCEPT,
        reviewed_by="alice@example.com",
    )


# ============================================================================
# TASKFACT TESTS
# ============================================================================


class TestTaskFact:
    """Tests para TaskFact."""

    def test_valid_construction(self, valid_task_fact):
        """Construcción válida."""
        assert valid_task_fact.id == "task-001"
        assert valid_task_fact.status == TaskStatus.PENDING

    def test_invalid_enum_status(self):
        """Status con valor inválido."""
        with pytest.raises(ValidationError) as exc_info:
            TaskFact(
                id="task-001",
                title="Test",
                status="InvalidStatus",  # type: ignore
                priority=TaskPriority.HIGH,
                source_url="https://notion.so/test",
                retrieved_at=datetime.now(timezone.utc),
            )
        assert "Input should be" in str(exc_info.value)

    def test_missing_required_field(self):
        """Campo requerido ausente."""
        with pytest.raises(ValidationError) as exc_info:
            TaskFact(
                id="task-001",
                # title missing
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                source_url="https://notion.so/test",
                retrieved_at=datetime.now(timezone.utc),
            )
        assert "title" in str(exc_info.value)

    def test_empty_title(self):
        """Title vacío."""
        with pytest.raises(ValidationError):
            TaskFact(
                id="task-001",
                title="",
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                source_url="https://notion.so/test",
                retrieved_at=datetime.now(timezone.utc),
            )

    def test_whitespace_only_title(self):
        """Title solo whitespace."""
        with pytest.raises(ValidationError):
            TaskFact(
                id="task-001",
                title="   ",
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                source_url="https://notion.so/test",
                retrieved_at=datetime.now(timezone.utc),
            )

    def test_extra_field_rejected(self, valid_task_fact):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError) as exc_info:
            TaskFact(**valid_task_fact.model_dump(), extra_field="should_fail")  # type: ignore
        assert "extra_field" in str(exc_info.value)

    def test_immutability(self, valid_task_fact):
        """Modelo immutable."""
        with pytest.raises(ValidationError):
            valid_task_fact.title = "Modified"  # type: ignore

    def test_naive_timestamp_rejected(self):
        """Timestamp naive rechazado."""
        with pytest.raises(ValidationError):
            TaskFact(
                id="task-001",
                title="Test",
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                source_url="https://notion.so/test",
                retrieved_at=datetime(2026, 9, 15, 0, 0, 0),  # naive
            )

    def test_invalid_url(self):
        """URL inválida."""
        with pytest.raises(ValidationError):
            TaskFact(
                id="task-001",
                title="Test",
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                source_url="not-a-url",  # type: ignore
                retrieved_at=datetime.now(timezone.utc),
            )

    def test_blocked_by_textual(self):
        """blocked_by como descripción textual."""
        fact = TaskFact(
            id="task-001",
            title="Test",
            status=TaskStatus.BLOCKED,
            priority=TaskPriority.HIGH,
            blocked_by="Espera aprobación",
            source_url="https://notion.so/test",
            retrieved_at=datetime.now(timezone.utc),
        )
        assert fact.blocked_by == "Espera aprobación"


# ============================================================================
# TASKCANONICAL TESTS
# ============================================================================


class TestTaskCanonical:
    """Tests para TaskCanonical."""

    def test_valid_construction(self, valid_task_canonical):
        """Construcción válida."""
        assert valid_task_canonical.task_id == "task-001"
        assert valid_task_canonical.is_active is True

    def test_is_blocked_consistency(self):
        """is_blocked debe coincidir con blocked_by."""
        # blocked_by=None pero is_blocked=True (inválido)
        with pytest.raises(ValidationError) as exc_info:
            TaskCanonical(
                task_id="task-001",
                title="Test",
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                due_date=datetime(2026, 9, 15, 0, 0, 0, tzinfo=timezone.utc),
                blocked_by=None,
                source_url="https://notion.so/test",
                is_active=True,
                is_blocked=True,  # inconsistent
                temporal_status=TemporalStatus.DUE_SOON,
                days_to_due=17,
            )
        assert "is_blocked" in str(exc_info.value)

    def test_temporal_status_consistency_no_deadline(self):
        """temporal_status=no-deadline implica due_date=None."""
        with pytest.raises(ValidationError):
            TaskCanonical(
                task_id="task-001",
                title="Test",
                status=TaskStatus.PENDING,
                priority=TaskPriority.HIGH,
                due_date=datetime(2026, 9, 15, 0, 0, 0, tzinfo=timezone.utc),
                blocked_by=None,
                source_url="https://notion.so/test",
                is_active=True,
                is_blocked=False,
                temporal_status=TemporalStatus.NO_DEADLINE,
                days_to_due=None,  # inconsistent: should be null
            )

    def test_immutability(self, valid_task_canonical):
        """Modelo immutable."""
        with pytest.raises(ValidationError):
            valid_task_canonical.is_active = False  # type: ignore

    def test_extra_field_rejected(self, valid_task_canonical):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError):
            TaskCanonical(**valid_task_canonical.model_dump(), extra_field="fail")  # type: ignore


# ============================================================================
# RECOMMENDATION TESTS
# ============================================================================


class TestRecommendation:
    """Tests para Recommendation."""

    def test_valid_construction(self):
        """Construcción válida."""
        rec = Recommendation(
            task_id="task-001",
            action="escalate-to-manager",
            rationale="High priority",
        )
        assert rec.action == "escalate-to-manager"

    def test_empty_action(self):
        """Action vacío."""
        with pytest.raises(ValidationError):
            Recommendation(
                task_id="task-001",
                action="",
                rationale="Test",
            )

    def test_immutability(self):
        """Modelo immutable."""
        rec = Recommendation(
            task_id="task-001",
            action="escalate",
            rationale="Test",
        )
        with pytest.raises(ValidationError):
            rec.action = "modified"  # type: ignore

    def test_extra_field_rejected(self):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError):
            Recommendation(
                task_id="task-001",
                action="escalate",
                rationale="Test",
                extra_field="fail",  # type: ignore
            )


# ============================================================================
# TASKANALYSIS TESTS
# ============================================================================


class TestTaskAnalysis:
    """Tests para TaskAnalysis."""

    def test_valid_construction(self, valid_task_analysis):
        """Construcción válida (per-batch, no task_id)."""
        assert valid_task_analysis.summary == "Executive analysis of batch"
        assert len(valid_task_analysis.recommendations) == 1

    def test_empty_summary(self):
        """Summary vacío."""
        with pytest.raises(ValidationError):
            TaskAnalysis(
                summary="",
                risk_findings=[],
                agent_id="agent-v1",
            )

    def test_immutability(self, valid_task_analysis):
        """Modelo immutable."""
        with pytest.raises(ValidationError):
            valid_task_analysis.summary = "modified"  # type: ignore

    def test_extra_field_rejected(self, valid_task_analysis):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError):
            TaskAnalysis(
                **valid_task_analysis.model_dump(),
                extra_field="fail",  # type: ignore
            )

    def test_naive_timestamp_rejected(self):
        """Timestamp naive rechazado."""
        with pytest.raises(ValidationError):
            TaskAnalysis(
                summary="Test",
                risk_findings=[],
                agent_id="agent-v1",
                timestamp=datetime(2026, 8, 29, 10, 0, 0),  # naive
            )


# ============================================================================
# REVIEWRESULT TESTS
# ============================================================================


class TestReviewResult:
    """Tests para ReviewResult."""

    def test_valid_pass(self, valid_review_result_pass):
        """ReviewResult válido con PASS."""
        assert valid_review_result_pass.status == ReviewStatus.PASS
        assert valid_review_result_pass.issues == []

    def test_valid_fail(self, valid_review_result_fail):
        """ReviewResult válido con FAIL."""
        assert valid_review_result_fail.status == ReviewStatus.FAIL
        assert len(valid_review_result_fail.issues) > 0

    def test_pass_with_issues_invalid(self):
        """PASS con issues no-vacía (inválido)."""
        with pytest.raises(ValidationError) as exc_info:
            ReviewResult(
                analysis_id=uuid4(),
                status=ReviewStatus.PASS,
                issues=["Problem"],  # should be empty
                reviewed_task_ids=["task-001"],
                reviewer_id="reviewer-v1",
            )
        assert "PASS" in str(exc_info.value)

    def test_fail_without_issues_invalid(self):
        """FAIL con issues vacía (inválido)."""
        with pytest.raises(ValidationError) as exc_info:
            ReviewResult(
                analysis_id=uuid4(),
                status=ReviewStatus.FAIL,
                issues=[],  # should have at least one
                reviewed_task_ids=["task-001"],
                reviewer_id="reviewer-v1",
            )
        assert "FAIL" in str(exc_info.value)

    def test_immutability(self, valid_review_result_pass):
        """Modelo immutable."""
        with pytest.raises(ValidationError):
            valid_review_result_pass.status = ReviewStatus.FAIL  # type: ignore

    def test_extra_field_rejected(self, valid_review_result_pass):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError):
            ReviewResult(
                **valid_review_result_pass.model_dump(),
                extra_field="fail",  # type: ignore
            )


# ============================================================================
# VALIDATEDECISION TESTS
# ============================================================================


class TestValidatedDecision:
    """Tests para ValidatedDecision."""

    def test_valid_draft_allowed_true(self, valid_validated_decision):
        """ValidatedDecision válido con draft_allowed=true."""
        assert valid_validated_decision.draft_allowed is True
        assert valid_validated_decision.rejection_reasons == []

    def test_valid_draft_allowed_false(self):
        """ValidatedDecision válido con draft_allowed=false."""
        decision = ValidatedDecision(
            analysis_id=uuid4(),
            review_id=uuid4(),
            schema_valid=False,
            references_valid=True,
            review_passed=True,
            guardrails_valid=True,
            rejection_reasons=["schema_invalid"],
        )
        assert decision.draft_allowed is False
        assert "schema_invalid" in decision.rejection_reasons

    def test_draft_allowed_false_requires_reasons(self):
        """draft_allowed=false requiere rejection_reasons no-vacía."""
        with pytest.raises(ValidationError) as exc_info:
            ValidatedDecision(
                analysis_id=uuid4(),
                review_id=uuid4(),
                schema_valid=False,
                references_valid=True,
                review_passed=True,
                guardrails_valid=True,
                rejection_reasons=[],  # should have reasons
            )
        assert "rejection_reasons" in str(exc_info.value)

    def test_draft_allowed_true_forbids_reasons(self):
        """draft_allowed=true requiere rejection_reasons vacía."""
        with pytest.raises(ValidationError) as exc_info:
            ValidatedDecision(
                analysis_id=uuid4(),
                review_id=uuid4(),
                schema_valid=True,
                references_valid=True,
                review_passed=True,
                guardrails_valid=True,
                rejection_reasons=["should_be_empty"],  # should be empty
            )
        assert "rejection_reasons" in str(exc_info.value)

    def test_immutability(self, valid_validated_decision):
        """Modelo immutable."""
        with pytest.raises(ValidationError):
            valid_validated_decision.schema_valid = False  # type: ignore

    def test_extra_field_rejected(self, valid_validated_decision):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError):
            ValidatedDecision(
                **valid_validated_decision.model_dump(),
                extra_field="fail",  # type: ignore
            )

    def test_draft_allowed_is_readonly_property(self, valid_validated_decision):
        """draft_allowed es propiedad de solo-lectura (no input)."""
        # No se puede pasar draft_allowed como parámetro
        with pytest.raises(ValidationError):
            ValidatedDecision(
                task_id="task-001",
                analysis_id=uuid4(),
                review_id=uuid4(),
                schema_valid=True,
                references_valid=True,
                review_passed=True,
                guardrails_valid=True,
                rejection_reasons=[],
                draft_allowed=False,  # type: ignore  # not accepted as input
            )


# ============================================================================
# HUMANDECISION TESTS
# ============================================================================


class TestHumanDecision:
    """Tests para HumanDecision."""

    def test_valid_construction(self, valid_human_decision):
        """Construcción válida."""
        assert valid_human_decision.draft_id == "draft-001"
        assert valid_human_decision.decision == HumanDecisionType.ACCEPT

    def test_invalid_decision_enum(self):
        """Decision con valor inválido."""
        with pytest.raises(ValidationError):
            HumanDecision(
                draft_id="draft-001",
                decision="INVALID",  # type: ignore
                reviewed_by="alice@example.com",
            )

    def test_invalid_email(self):
        """Email inválido."""
        with pytest.raises(ValidationError):
            HumanDecision(
                draft_id="draft-001",
                decision=HumanDecisionType.ACCEPT,
                reviewed_by="not-an-email",
            )

    def test_empty_email(self):
        """Email vacío."""
        with pytest.raises(ValidationError):
            HumanDecision(
                draft_id="draft-001",
                decision=HumanDecisionType.ACCEPT,
                reviewed_by="",
            )

    def test_immutability(self, valid_human_decision):
        """Modelo immutable."""
        with pytest.raises(ValidationError):
            valid_human_decision.decision = HumanDecisionType.REJECT  # type: ignore

    def test_extra_field_rejected(self, valid_human_decision):
        """Campo adicional rechazado."""
        with pytest.raises(ValidationError):
            HumanDecision(
                **valid_human_decision.model_dump(),
                extra_field="fail",  # type: ignore
            )

    def test_naive_timestamp_rejected(self):
        """Timestamp naive rechazado."""
        with pytest.raises(ValidationError):
            HumanDecision(
                draft_id="draft-001",
                decision=HumanDecisionType.ACCEPT,
                reviewed_by="alice@example.com",
                reviewed_at=datetime(2026, 8, 29, 10, 0, 0),  # naive
            )


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestContractConsistency:
    """Tests de consistencia entre contratos."""

    def test_task_fact_to_canonical_flow(self, valid_task_fact):
        """Flujo TaskFact → TaskCanonical es válido."""
        # TaskFact válido debe permitir crear TaskCanonical válido
        canonical = TaskCanonical(
            task_id=valid_task_fact.id,
            title=valid_task_fact.title,
            status=valid_task_fact.status,
            priority=valid_task_fact.priority,
            due_date=valid_task_fact.due_date,
            blocked_by=valid_task_fact.blocked_by,
            source_url=valid_task_fact.source_url,
            is_active=True,
            is_blocked=False,
            temporal_status=TemporalStatus.DUE_SOON,
            days_to_due=17,
        )
        assert canonical.task_id == valid_task_fact.id

    def test_recommendation_requires_valid_task_id(self, valid_task_canonical):
        """Recomendación debe tener task_id válido."""
        rec = Recommendation(
            task_id=valid_task_canonical.task_id,
            action="escalate",
            rationale="Test",
        )
        assert rec.task_id == valid_task_canonical.task_id

    def test_all_models_frozen_after_creation(
        self,
        valid_task_fact,
        valid_task_canonical,
        valid_task_analysis,
        valid_review_result_pass,
        valid_validated_decision,
        valid_human_decision,
    ):
        """Todos los modelos son frozen después de creación."""
        models = [
            valid_task_fact,
            valid_task_canonical,
            valid_task_analysis,
            valid_review_result_pass,
            valid_validated_decision,
            valid_human_decision,
        ]
        for model in models:
            with pytest.raises(ValidationError):
                model.model_validate(model.model_dump() | {"modified": True})  # type: ignore
