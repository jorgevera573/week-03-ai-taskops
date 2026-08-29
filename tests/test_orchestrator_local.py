"""Tests for Task Orchestrator (local, no MCP)."""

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
from src.orchestration import FinalStatus, OrchestratorConfig, RunState, TaskOrchestrator

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def canonical_batch():
    """Batch of canonical tasks for orchestration."""
    return [
        TaskCanonical(
            task_id="task-001",
            title="Urgent task",
            status=TaskStatus.PENDING,
            priority=TaskPriority.HIGH,
            due_date=datetime(2026, 8, 30, 0, 0, 0, tzinfo=timezone.utc),
            blocked_by=None,
            source_url="https://notion.so/001",
            is_active=True,
            is_blocked=False,
            temporal_status=TemporalStatus.DUE_SOON,
            days_to_due=2,
        ),
        TaskCanonical(
            task_id="task-002",
            title="Completed task",
            status=TaskStatus.COMPLETED,
            priority=TaskPriority.LOW,
            due_date=datetime(2026, 8, 15, 0, 0, 0, tzinfo=timezone.utc),
            blocked_by=None,
            source_url="https://notion.so/002",
            is_active=False,
            is_blocked=False,
            temporal_status=TemporalStatus.OVERDUE,
            days_to_due=-14,
        ),
    ]


# ============================================================================
# SCENARIO 1: Happy Path
# ============================================================================


class TestHappyPath:
    """Happy path: Analyst → Reviewer (PASS) → Post-Validator (draft=true)."""

    def analyst_adapter(self, canonical_batch):
        """Mock analyst that returns valid analysis."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Valid analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(
                    task_id="task-001",
                    action="escalate",
                    rationale="High priority",
                )
            ],
            agent_id="task-analyst-v1",
        )

    def reviewer_adapter(self, canonical_batch, analysis):
        """Mock reviewer that returns PASS."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="report-reviewer-v1",
        )

    def test_happy_path_returns_decision(self, canonical_batch):
        """Happy path returns ValidatedDecision with draft_allowed=true."""
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.analyst_adapter(canonical_batch),
            reviewer=lambda ct, a: self.reviewer_adapter(canonical_batch, a),
            config=OrchestratorConfig(max_iterations=3, max_handoffs=10),
        )

        result, state = orchestrator.run(canonical_batch)

        # Result should be ValidatedDecision
        assert hasattr(result, "draft_allowed")
        assert result.draft_allowed is True

        # State tracking
        assert state.final_status == FinalStatus.READY_FOR_DRAFT.value
        assert state.canonical_count == 2
        assert state.analyst_status == "SUCCESS"
        assert state.reviewer_status == "SUCCESS"
        assert state.post_validation_status == "SUCCESS"
        assert state.handoff_count == 2
        assert state.errors == []


# ============================================================================
# SCENARIO 2: Analyst Failure
# ============================================================================


class TestAnalystFailure:
    """Analyst fails → STOP_ANALYST_FAILURE, Reviewer never called."""

    def failing_analyst(self, canonical_batch):
        """Mock analyst that raises error."""
        raise ValueError("Analyst crashed")

    def test_analyst_failure_stops_immediately(self, canonical_batch):
        """Analyst failure stops chain."""
        orchestrator = TaskOrchestrator(
            analyst=self.failing_analyst,
            reviewer=lambda ct, a: None,  # Should never be called
            config=OrchestratorConfig(),
        )

        result, state = orchestrator.run(canonical_batch)

        # Result should be RunState (not ValidatedDecision)
        assert isinstance(result, RunState)

        # State shows failure
        assert state.final_status == FinalStatus.STOP_ANALYST_FAILURE.value
        assert state.analyst_status == "FAILURE"
        assert state.reviewer_status == "PENDING"  # Never called
        assert state.review_id is None
        assert len(state.errors) > 0
        assert "Analyst crashed" in state.errors[0]


# ============================================================================
# SCENARIO 3: Reviewer FAIL → draft=false
# ============================================================================


class TestReviewerFail:
    """Reviewer returns FAIL → draft_allowed=false → STOP_POST_VALIDATION."""

    def analyst_adapter(self, canonical_batch):
        """Mock analyst."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Analysis",
            risk_findings=[],
            recommendations=[],
            agent_id="task-analyst-v1",
        )

    def failing_reviewer(self, canonical_batch, analysis):
        """Mock reviewer that returns FAIL."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.FAIL,
            issues=["INCOHERENT"],
            reviewed_task_ids=["task-001"],
            reviewer_id="report-reviewer-v1",
        )

    def test_reviewer_fail_blocks_draft(self, canonical_batch):
        """Reviewer FAIL leads to draft_allowed=false."""
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.analyst_adapter(canonical_batch),
            reviewer=lambda ct, a: self.failing_reviewer(canonical_batch, a),
            config=OrchestratorConfig(),
        )

        result, state = orchestrator.run(canonical_batch)

        # Result should be RunState (draft blocked)
        assert isinstance(result, RunState)
        assert state.final_status == FinalStatus.STOP_POST_VALIDATION.value
        assert state.draft_allowed is False


# ============================================================================
# SCENARIO 4: T-99 Reference (nonexistent task)
# ============================================================================


class TestNonexistentTaskReference:
    """Analyst recommends T-99 (nonexistent) + Reviewer PASS → Post-Validator blocks."""

    def analyst_with_bad_ref(self, canonical_batch):
        """Analyst recommends nonexistent task."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(
                    task_id="task-nonexistent-99",
                    action="escalate",
                    rationale="Related task",
                )
            ],
            agent_id="task-analyst-v1",
        )

    def pass_reviewer(self, canonical_batch, analysis):
        """Reviewer wrongly returns PASS."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="report-reviewer-v1",
        )

    def test_post_validator_catches_bad_ref(self, canonical_batch):
        """Post-validator catches bad reference despite Reviewer PASS."""
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.analyst_with_bad_ref(canonical_batch),
            reviewer=lambda ct, a: self.pass_reviewer(canonical_batch, a),
            config=OrchestratorConfig(),
        )

        result, state = orchestrator.run(canonical_batch)

        # Result should be RunState (draft blocked by post-validator)
        assert isinstance(result, RunState)
        assert state.final_status == FinalStatus.STOP_POST_VALIDATION.value
        assert state.draft_allowed is False
        assert len(state.errors) > 0


# ============================================================================
# SCENARIO 5: Recommendation on Completed Task
# ============================================================================


class TestRecommendationOnCompleted:
    """Recommendation on Completed task + Reviewer PASS → Post-validator guardrail blocks."""

    def analyst_rec_on_completed(self, canonical_batch):
        """Analyst recommends action on completed task."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(
                    task_id="task-002",  # Completed task
                    action="escalate",
                    rationale="Action needed",
                )
            ],
            agent_id="task-analyst-v1",
        )

    def pass_reviewer(self, canonical_batch, analysis):
        """Reviewer wrongly returns PASS."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-002"],
            reviewer_id="report-reviewer-v1",
        )

    def test_guardrail_blocks_completed_rec(self, canonical_batch):
        """Post-validator guardrail blocks recommendation on completed task."""
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.analyst_rec_on_completed(canonical_batch),
            reviewer=lambda ct, a: self.pass_reviewer(canonical_batch, a),
            config=OrchestratorConfig(),
        )

        result, state = orchestrator.run(canonical_batch)

        # Result should be RunState (guardrail blocked)
        assert isinstance(result, RunState)
        assert state.final_status == FinalStatus.STOP_POST_VALIDATION.value
        assert state.draft_allowed is False


# ============================================================================
# SCENARIO 6: Iteration Limit
# ============================================================================


class TestIterationLimit:
    """Iteration limit prevents runaway loops."""

    def happy_analyst(self, canonical_batch):
        """Mock analyst."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Analysis",
            risk_findings=[],
            recommendations=[],
            agent_id="task-analyst-v1",
        )

    def happy_reviewer(self, canonical_batch, analysis):
        """Mock reviewer."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="report-reviewer-v1",
        )

    def test_iteration_limit_blocks_runaway(self, canonical_batch):
        """Iteration limit stops orchestration if exceeded."""
        # Set max_iterations to 0 to trigger limit immediately
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.happy_analyst(canonical_batch),
            reviewer=lambda ct, a: self.happy_reviewer(canonical_batch, a),
            config=OrchestratorConfig(max_iterations=0, max_handoffs=100),
        )

        _result, state = orchestrator.run(canonical_batch)

        # Should hit iteration limit
        assert state.final_status == FinalStatus.STOP_ITERATION_LIMIT.value


# ============================================================================
# SCENARIO 7: Handoff Limit
# ============================================================================


class TestHandoffLimit:
    """Handoff limit prevents too many hand-offs."""

    def happy_analyst(self, canonical_batch):
        """Mock analyst."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Analysis",
            risk_findings=[],
            recommendations=[],
            agent_id="task-analyst-v1",
        )

    def happy_reviewer(self, canonical_batch, analysis):
        """Mock reviewer."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="report-reviewer-v1",
        )

    def test_handoff_limit(self, canonical_batch):
        """Handoff limit triggers when exceeded."""
        # Set max_handoffs to 1 (need 2 for Analyst + Reviewer)
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.happy_analyst(canonical_batch),
            reviewer=lambda ct, a: self.happy_reviewer(canonical_batch, a),
            config=OrchestratorConfig(max_iterations=10, max_handoffs=1),
        )

        _result, state = orchestrator.run(canonical_batch)

        # Should hit handoff limit
        assert state.final_status == FinalStatus.STOP_HANDOFF_LIMIT.value


# ============================================================================
# SCENARIO 8: ID Preservation
# ============================================================================


class TestIDPreservation:
    """analysis_id and review_id preserved through chain."""

    def analyst_with_id(self, canonical_batch, analysis_id):
        """Return analysis with specific ID."""

        def adapter(_):
            return TaskAnalysis(
                analysis_id=analysis_id,
                summary="Analysis",
                risk_findings=[],
                recommendations=[],
                agent_id="task-analyst-v1",
            )

        return adapter

    def reviewer_with_id(self, analysis_id):
        """Return review that preserves analysis_id."""

        def adapter(_, analysis):
            return ReviewResult(
                analysis_id=analysis.analysis_id,
                status=ReviewStatus.PASS,
                issues=[],
                reviewed_task_ids=["task-001"],
                reviewer_id="report-reviewer-v1",
            )

        return adapter

    def test_analysis_id_preserved(self, canonical_batch):
        """analysis_id flows through all stages."""
        original_analysis_id = uuid4()
        orchestrator = TaskOrchestrator(
            analyst=self.analyst_with_id(canonical_batch, original_analysis_id),
            reviewer=self.reviewer_with_id(original_analysis_id),
            config=OrchestratorConfig(),
        )

        _result, state = orchestrator.run(canonical_batch)

        # Verify ID preservation
        assert state.analysis_id == original_analysis_id
        assert state.review_id is not None


# ============================================================================
# SCENARIO 9: draft_allowed from ValidatedDecision only
# ============================================================================


class TestDraftAllowedSource:
    """draft_allowed comes ONLY from ValidatedDecision, not from Reviewer."""

    def analyst_adapter(self, canonical_batch):
        """Mock analyst."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Analysis",
            risk_findings=[],
            recommendations=[
                Recommendation(
                    task_id="task-001",
                    action="escalate",
                    rationale="Escalate",
                )
            ],
            agent_id="task-analyst-v1",
        )

    def pass_reviewer(self, canonical_batch, analysis):
        """Reviewer returns PASS."""
        return ReviewResult(
            analysis_id=analysis.analysis_id,
            status=ReviewStatus.PASS,
            issues=[],
            reviewed_task_ids=["task-001"],
            reviewer_id="report-reviewer-v1",
        )

    def test_draft_from_validator_only(self, canonical_batch):
        """RunState.draft_allowed comes from Post-Validator, not Reviewer."""
        orchestrator = TaskOrchestrator(
            analyst=lambda ct: self.analyst_adapter(canonical_batch),
            reviewer=lambda ct, a: self.pass_reviewer(canonical_batch, a),
            config=OrchestratorConfig(),
        )

        _result, state = orchestrator.run(canonical_batch)

        # draft_allowed should be set by Post-Validator
        assert state.draft_allowed is not None
        assert isinstance(state.draft_allowed, bool)
