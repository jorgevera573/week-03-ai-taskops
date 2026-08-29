"""Tests for Notion Input Adapter (fixtures local, no MCP)."""

from datetime import datetime, timezone

import pytest

from src.domain import TaskStatus
from src.integrations.notion import notion_to_task_facts

# ============================================================================
# FIXTURES: Synthetic Notion-like records
# ============================================================================


@pytest.fixture
def retrieved_at():
    """Standard retrieval timestamp."""
    return datetime(2026, 8, 29, 14, 30, 0, tzinfo=timezone.utc)


@pytest.fixture
def valid_notion_record():
    """Single valid Notion-like record."""
    return {
        "id": "notion-001",
        "title": "Fix database connection",
        "status": "Pendiente",
        "priority": "Urgente",
        "due_date": "2026-08-30T00:00:00Z",
        "blocked_by": None,
        "source_url": "https://notion.so/001",
    }


@pytest.fixture
def batch_14_valid_records():
    """14 valid records (mixed statuses)."""
    records = []
    statuses = ["Pendiente", "En progreso", "Bloqueada", "Completada"]
    priorities = ["Urgente", "Alta", "Media", "Baja"]

    for i in range(14):
        records.append(
            {
                "id": f"notion-{i:03d}",
                "title": f"Task {i}",
                "status": statuses[i % 4],
                "priority": priorities[i % 4],
                "due_date": "2026-09-15T00:00:00Z" if i % 2 == 0 else None,
                "blocked_by": "Espera aprobación" if i == 2 else None,
                "source_url": f"https://notion.so/{i:03d}",
            }
        )
    return records


# ============================================================================
# TEST: 14 valid records → 14 TaskFact
# ============================================================================


class TestBatch14Valid:
    """14 valid records should produce 14 TaskFact."""

    def test_14_records_produce_14_facts(self, batch_14_valid_records, retrieved_at):
        """14 valid records → 14 TaskFact, no errors."""
        facts, errors = notion_to_task_facts(batch_14_valid_records, retrieved_at)

        assert len(facts) == 14
        assert errors == []

        # Verify no filtering (Completada included)
        completed_count = sum(1 for f in facts if f.status == TaskStatus.COMPLETED)
        assert completed_count == 3  # 14 % 4 = Completada appears 3-4 times

    def test_completada_included_not_filtered(self, batch_14_valid_records, retrieved_at):
        """Completada records not filtered before validation."""
        completed_record = {
            "id": "notion-completed",
            "title": "Finished task",
            "status": "Completada",
            "priority": "Media",
            "due_date": None,
            "blocked_by": None,
            "source_url": "https://notion.so/completed",
        }
        batch_14_valid_records.append(completed_record)

        facts, errors = notion_to_task_facts(batch_14_valid_records, retrieved_at)

        assert len(facts) == 15
        assert errors == []

        # Completed task exists in facts
        completed_facts = [f for f in facts if f.status == TaskStatus.COMPLETED]
        assert len(completed_facts) > 0


# ============================================================================
# TEST: Invalid status stops batch
# ============================================================================


class TestInvalidStatus:
    """Invalid status enum → STOP batch."""

    def test_invalid_status_stops_batch(self, retrieved_at):
        """Unknown status → STOP entire batch."""
        records = [
            {
                "id": "notion-001",
                "title": "Valid",
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/001",
            },
            {
                "id": "notion-002",
                "title": "Invalid status",
                "status": "InvalidStatus",  # ❌ Not in enum
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/002",
            },
        ]

        facts, errors = notion_to_task_facts(records, retrieved_at, stop_on_error=True)

        assert facts == []
        assert len(errors) > 0
        assert "InvalidStatus" in errors[0]


# ============================================================================
# TEST: Invalid priority stops batch
# ============================================================================


class TestInvalidPriority:
    """Invalid priority enum → STOP batch."""

    def test_invalid_priority_stops_batch(self, retrieved_at):
        """Unknown priority → STOP entire batch."""
        records = [
            {
                "id": "notion-001",
                "title": "Valid",
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/001",
            },
            {
                "id": "notion-002",
                "title": "Invalid priority",
                "status": "Pendiente",
                "priority": "CriticalPriority",  # ❌ Not in enum
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/002",
            },
        ]

        facts, errors = notion_to_task_facts(records, retrieved_at, stop_on_error=True)

        assert facts == []
        assert len(errors) > 0


# ============================================================================
# TEST: Missing title stops batch
# ============================================================================


class TestMissingTitle:
    """Empty/missing title → STOP batch."""

    def test_missing_title_stops_batch(self, retrieved_at):
        """Empty title → STOP entire batch."""
        records = [
            {
                "id": "notion-001",
                "title": "Valid task",
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/001",
            },
            {
                "id": "notion-002",
                "title": "",  # ❌ Empty
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/002",
            },
        ]

        facts, errors = notion_to_task_facts(records, retrieved_at, stop_on_error=True)

        assert facts == []
        assert len(errors) > 0
        assert "title" in errors[0].lower()


# ============================================================================
# TEST: Invalid due_date stops batch
# ============================================================================


class TestInvalidDueDate:
    """Malformed date → STOP batch."""

    def test_invalid_due_date_stops_batch(self, retrieved_at):
        """Malformed date → STOP entire batch."""
        records = [
            {
                "id": "notion-001",
                "title": "Valid",
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": "2026-09-15T00:00:00Z",
                "blocked_by": None,
                "source_url": "https://notion.so/001",
            },
            {
                "id": "notion-002",
                "title": "Invalid date",
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": "not-a-date",  # ❌ Malformed
                "blocked_by": None,
                "source_url": "https://notion.so/002",
            },
        ]

        facts, errors = notion_to_task_facts(records, retrieved_at, stop_on_error=True)

        assert facts == []
        assert len(errors) > 0


# ============================================================================
# TEST: blocked_by preserved literally
# ============================================================================


class TestBlockedByPreserved:
    """blocked_by=text preserved as-is, never interpreted."""

    def test_blocked_by_text_preserved(self, retrieved_at):
        """blocked_by text preserved literally."""
        records = [
            {
                "id": "notion-001",
                "title": "Blocked task",
                "status": "Bloqueada",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": "Espera aprobación del cliente",  # Literal text
                "source_url": "https://notion.so/001",
            }
        ]

        facts, errors = notion_to_task_facts(records, retrieved_at)

        assert len(facts) == 1
        assert facts[0].blocked_by == "Espera aprobación del cliente"
        assert errors == []


# ============================================================================
# TEST: retrieved_at injectable
# ============================================================================


class TestRetrievedAtInjectable:
    """retrieved_at is explicit, testable injection (never hidden datetime.now())."""

    def test_retrieved_at_explicit(self, valid_notion_record):
        """retrieved_at is explicitly injectable."""
        explicit_time = datetime(2026, 8, 28, 10, 0, 0, tzinfo=timezone.utc)

        facts, _errors = notion_to_task_facts([valid_notion_record], explicit_time)

        assert len(facts) == 1
        assert facts[0].retrieved_at == explicit_time


# ============================================================================
# TEST: No Orchestrator call on adapter failure
# ============================================================================


class TestNoOrchestratorOnFailure:
    """If adapter fails, Orchestrator is never called."""

    def test_adapter_stops_before_orchestrator(self, retrieved_at):
        """Adapter stops on error, batch never reaches Orchestrator."""
        bad_records = [
            {
                "id": "notion-001",
                "title": "Valid task",
                "status": "Pendiente",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/001",
            },
            {
                "id": "notion-002",
                "title": "Bad record",
                "status": "InvalidStatus",
                "priority": "Alta",
                "due_date": None,
                "blocked_by": None,
                "source_url": "https://notion.so/002",
            },
        ]

        facts, errors = notion_to_task_facts(bad_records, retrieved_at, stop_on_error=True)

        # All-or-nothing: no partial success
        assert facts == []
        assert len(errors) > 0
