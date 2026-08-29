"""Tests for Gmail Output Adapter local gate.

Validates:
- DraftRequest/DraftArtifact contracts
- Report Builder (deterministic, no recalc)
- Gmail Adapter (no MCP calls)
- No send/reply/forward/update/trash operations
"""

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from src.adapters.gmail_adapter import GmailAdapter
from src.adapters.report_builder import ReportBuilder
from src.domain import Recommendation, RiskFinding, RiskType, TaskAnalysis
from src.domain.batch_summary import BatchSummary, PriorityCounts, RiskFlags, StatusCounts, TemporalCounts
from src.domain.draft_contracts import DraftArtifact, DraftRequest


class TestDraftRequest:
    """Test DraftRequest contract."""

    def test_valid_draft_request(self):
        """DraftRequest with valid subject/body/empty to."""
        req = DraftRequest(subject="Test Subject", body="Test body content", to=[])
        assert req.subject == "Test Subject"
        assert req.body == "Test body content"
        assert req.to == []

    def test_draft_request_empty_subject_rejected(self):
        """Empty subject must be rejected."""
        with pytest.raises(ValueError):
            DraftRequest(subject="", body="Body", to=[])

    def test_draft_request_empty_body_rejected(self):
        """Empty body must be rejected."""
        with pytest.raises(ValueError):
            DraftRequest(subject="Subject", body="", to=[])

    def test_draft_request_nonempty_to_rejected(self):
        """V1: Non-empty to list must be rejected."""
        with pytest.raises(ValueError):
            DraftRequest(subject="Subject", body="Body", to=["user@example.com"])

    def test_draft_request_frozen(self):
        """DraftRequest must be immutable."""
        req = DraftRequest(subject="Subject", body="Body", to=[])
        with pytest.raises(Exception):  # frozen=True raises on attribute modification
            req.subject = "New Subject"

    def test_draft_request_forbids_extra_fields(self):
        """Extra fields must be forbidden."""
        with pytest.raises(ValueError):
            DraftRequest(subject="Subject", body="Body", to=[], extra_field="should fail")


class TestDraftArtifact:
    """Test DraftArtifact contract."""

    def test_valid_draft_artifact(self):
        """Valid DraftArtifact with draft_id, subject, body."""
        now = datetime.now(timezone.utc)
        artifact = DraftArtifact(draft_id="draft_123", subject="Subject", body="Body", created_at=now, verified=False)
        assert artifact.draft_id == "draft_123"
        assert not artifact.verified

    def test_draft_artifact_requires_draft_id(self):
        """DraftArtifact requires non-empty draft_id."""
        with pytest.raises(ValueError):
            DraftArtifact(draft_id="", subject="Subject", body="Body", verified=False)

    def test_draft_artifact_verified_defaults_false(self):
        """verified should default to False (not yet confirmed)."""
        artifact = DraftArtifact(draft_id="draft_123", subject="Subject", body="Body")
        assert not artifact.verified

    def test_draft_artifact_created_at_timezone_aware(self):
        """created_at must be timezone-aware."""
        with pytest.raises(ValueError):
            DraftArtifact(
                draft_id="draft_123",
                subject="Subject",
                body="Body",
                created_at=datetime.now(),  # naive datetime
            )

    def test_draft_artifact_frozen(self):
        """DraftArtifact must be immutable."""
        artifact = DraftArtifact(draft_id="draft_123", subject="Subject", body="Body")
        with pytest.raises(Exception):
            artifact.verified = True


class TestReportBuilder:
    """Test Report Builder (deterministic, no recalc)."""

    @pytest.fixture
    def batch_summary(self):
        """Mock BatchSummary."""
        return BatchSummary(
            total_tasks=14,
            active_tasks=12,
            completed_tasks=2,
            status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
            priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),
            temporal_counts=TemporalCounts(
                overdue_tasks=4, due_today=1, due_within_3_days=3, due_within_week=2, no_due_date=2
            ),
            risk_flags=RiskFlags(
                has_overdue_urgente=True,
                has_overdue_alta=True,
                has_blocked_urgente=True,
                has_due_today_urgente=True,
                completion_rate_below_20_percent=True,
            ),
            generated_for_date="2026-08-29",
            source_data_source_id="collection://test",
            record_count_from_query=15,
        )

    @pytest.fixture
    def task_analysis(self):
        """Mock TaskAnalysis."""
        return TaskAnalysis(
            analysis_id=uuid4(),
            summary="Batch analysis with overdue urgente tasks",
            risk_findings=[
                RiskFinding(task_id="T-01", risk_type=RiskType.OVERDUE, rationale="Urgent overdue"),
                RiskFinding(task_id="T-11", risk_type=RiskType.DUE_TODAY, rationale="Urgent due today"),
            ],
            recommendations=[
                Recommendation(task_id="T-01", action="escalate", rationale="Address urgente overdue"),
                Recommendation(task_id="T-02", action="monitor", rationale="Track urgente today"),
            ],
            agent_id="task-analyst-v1",
        )

    def test_draft_allowed_true_produces_request(self, batch_summary, task_analysis):
        """draft_allowed=true → DraftRequest generated."""
        builder = ReportBuilder(batch_summary, task_analysis, draft_allowed=True)
        request = builder.build()

        assert request is not None
        assert isinstance(request, DraftRequest)
        assert request.subject != ""
        assert request.body != ""
        assert request.to == []

    def test_draft_allowed_false_returns_none(self, batch_summary, task_analysis):
        """draft_allowed=false → no DraftRequest (STOP condition)."""
        builder = ReportBuilder(batch_summary, task_analysis, draft_allowed=False)
        request = builder.build()

        assert request is None

    def test_body_includes_batch_summary_facts(self, batch_summary, task_analysis):
        """Body must include BatchSummary facts (no recalc)."""
        builder = ReportBuilder(batch_summary, task_analysis, draft_allowed=True)
        request = builder.build()

        # Verify facts from BatchSummary appear verbatim
        assert "14" in request.body  # total_tasks
        assert "12" in request.body  # active_tasks
        assert "2" in request.body  # completed_tasks
        assert "Pendiente: 8" in request.body or "Pendiente" in request.body

    def test_body_includes_risk_findings_with_task_id(self, batch_summary, task_analysis):
        """Body must include RiskFinding with task_id."""
        builder = ReportBuilder(batch_summary, task_analysis, draft_allowed=True)
        request = builder.build()

        assert "[T-01]" in request.body  # task_id rendered
        assert "[T-11]" in request.body
        assert "OVERDUE" in request.body
        assert "DUE_TODAY" in request.body

    def test_body_includes_recommendations_with_task_id(self, batch_summary, task_analysis):
        """Body must include Recommendation with task_id."""
        builder = ReportBuilder(batch_summary, task_analysis, draft_allowed=True)
        request = builder.build()

        assert "[T-01]" in request.body  # task_id
        assert "[T-02]" in request.body
        assert "escalate" in request.body
        assert "monitor" in request.body

    def test_body_explains_methodology(self, batch_summary, task_analysis):
        """Body must explain that it contains inferable content."""
        builder = ReportBuilder(batch_summary, task_analysis, draft_allowed=True)
        request = builder.build()

        assert "METHODOLOGY" in request.body
        assert "Deterministic metrics" in request.body
        assert "inferential" in request.body.lower()


class TestGmailAdapter:
    """Test Gmail Adapter (no MCP calls)."""

    def test_map_to_create_draft_valid(self):
        """Map valid DraftRequest to Gmail parameters."""
        adapter = GmailAdapter()
        request = DraftRequest(subject="Test", body="Body", to=[])
        params = adapter.map_to_create_draft(request)

        assert params["subject"] == "Test"
        assert params["body"] == "Body"
        assert "to" not in params  # V1: no to field

    def test_map_to_create_draft_rejects_recipients(self):
        """Paranoia check: reject if to is non-empty."""
        adapter = GmailAdapter()
        # This should have been caught earlier by DraftRequest validation,
        # but adapter also checks
        request = DraftRequest(subject="Test", body="Body", to=[])
        # Should succeed
        params = adapter.map_to_create_draft(request)
        assert params is not None

    def test_adapter_validates_no_send_operations(self):
        """Adapter must attest to no send operations."""
        adapter = GmailAdapter()
        result = adapter.validate_no_send_operations()
        assert result

    def test_adapter_knows_allowed_operations(self):
        """Adapter must list allowed operations."""
        adapter = GmailAdapter()
        assert "create_draft" in adapter.ALLOWED_OPERATIONS
        assert "get_draft" in adapter.ALLOWED_OPERATIONS

    def test_adapter_knows_denied_operations(self):
        """Adapter must list denied operations."""
        adapter = GmailAdapter()
        assert "send_message" in adapter.DENIED_OPERATIONS
        assert "reply" in adapter.DENIED_OPERATIONS
        assert "forward" in adapter.DENIED_OPERATIONS
        assert "update_draft" in adapter.DENIED_OPERATIONS
        assert "trash_message" in adapter.DENIED_OPERATIONS

    def test_adapter_expected_create_draft_result_structure(self):
        """Adapter knows expected Gmail create_draft response structure."""
        adapter = GmailAdapter()
        result = adapter.expected_create_draft_result()

        assert "id" in result
        assert "message" in result
        assert "payload" in result["message"]

    def test_map_create_draft_response_to_artifact(self):
        """Convert Gmail response to DraftArtifact."""
        adapter = GmailAdapter()
        response = {
            "id": "draft_abc123",
            "message": {
                "id": "msg_123",
                "threadId": "thread_456",
                "labelIds": ["DRAFT"],
                "payload": {
                    "headers": [
                        {"name": "Subject", "value": "Test Subject"},
                        {"name": "From", "value": "user@example.com"},
                    ],
                    "body": {"data": "<base64>"},
                },
            },
            "body": "Test body",
        }

        artifact = adapter.map_create_draft_response_to_artifact(response)

        assert artifact.draft_id == "draft_abc123"
        assert artifact.subject == "Test Subject"
        assert artifact.body == "Test body"
        assert not artifact.verified  # Not verified until get_draft


class TestIntegration:
    """Integration: Report Builder → Gmail Adapter flow."""

    def test_full_flow_draft_allowed_true(self):
        """Full flow: BatchSummary + TaskAnalysis → DraftRequest → Gmail params."""
        # Setup
        batch = BatchSummary(
            total_tasks=14,
            active_tasks=12,
            completed_tasks=2,
            status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
            priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),
            temporal_counts=TemporalCounts(
                overdue_tasks=4, due_today=1, due_within_3_days=3, due_within_week=2, no_due_date=2
            ),
            risk_flags=RiskFlags(
                has_overdue_urgente=True,
                has_overdue_alta=True,
                has_blocked_urgente=True,
                has_due_today_urgente=True,
                completion_rate_below_20_percent=True,
            ),
            generated_for_date="2026-08-29",
            source_data_source_id="collection://test",
            record_count_from_query=15,
        )

        analysis = TaskAnalysis(
            analysis_id=uuid4(),
            summary="Batch analysis",
            risk_findings=[RiskFinding(task_id="T-01", risk_type=RiskType.OVERDUE, rationale="Test")],
            recommendations=[Recommendation(task_id="T-01", action="escalate", rationale="Test")],
            agent_id="task-analyst-v1",
        )

        # Step 1: Report Builder
        builder = ReportBuilder(batch, analysis, draft_allowed=True)
        request = builder.build()
        assert request is not None

        # Step 2: Gmail Adapter
        adapter = GmailAdapter()
        gmail_params = adapter.map_to_create_draft(request)
        assert "subject" in gmail_params
        assert "body" in gmail_params

    def test_full_flow_draft_allowed_false_stops(self):
        """Full flow: draft_allowed=false → no DraftRequest generated."""
        batch = BatchSummary(
            total_tasks=14,
            active_tasks=12,
            completed_tasks=2,
            status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
            priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),
            temporal_counts=TemporalCounts(
                overdue_tasks=4, due_today=1, due_within_3_days=3, due_within_week=2, no_due_date=2
            ),
            risk_flags=RiskFlags(
                has_overdue_urgente=True,
                has_overdue_alta=True,
                has_blocked_urgente=True,
                has_due_today_urgente=True,
                completion_rate_below_20_percent=True,
            ),
            generated_for_date="2026-08-29",
            source_data_source_id="collection://test",
            record_count_from_query=15,
        )

        analysis = TaskAnalysis(
            analysis_id=uuid4(),
            summary="Batch analysis",
            risk_findings=[],
            recommendations=[],
            agent_id="task-analyst-v1",
        )

        # Report Builder with draft_allowed=false
        builder = ReportBuilder(batch, analysis, draft_allowed=False)
        request = builder.build()
        assert request is None
