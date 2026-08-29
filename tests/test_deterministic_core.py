"""Tests para deterministic core (funciones puras)."""

from datetime import datetime, timezone

import pytest

from src.domain import (
    TaskFact,
    TaskPriority,
    TaskStatus,
    TemporalStatus,
)
from src.validation import (
    calculate_days_to_due,
    calculate_is_active,
    calculate_is_blocked,
    canonicalize_task,
    canonicalize_tasks,
    classify_temporal_status,
    count_active_tasks,
    count_inactive_tasks,
    filter_active_tasks,
)

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def run_date():
    """Fecha de referencia para pruebas: 2026-08-28."""
    return datetime(2026, 8, 28, 0, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def task_pending():
    """Tarea Pendiente."""
    return TaskFact(
        id="task-001",
        title="Pending Task",
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        due_date=datetime(2026, 9, 4, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/pending",
        retrieved_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def task_in_progress():
    """Tarea En progreso."""
    return TaskFact(
        id="task-002",
        title="In Progress Task",
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.MEDIUM,
        due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/inprogress",
        retrieved_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def task_blocked():
    """Tarea Bloqueada."""
    return TaskFact(
        id="task-003",
        title="Blocked Task",
        status=TaskStatus.BLOCKED,
        priority=TaskPriority.LOW,
        due_date=None,
        blocked_by="Espera aprobación",
        source_url="https://notion.so/blocked",
        retrieved_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def task_completed():
    """Tarea Completada."""
    return TaskFact(
        id="task-004",
        title="Completed Task",
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.LOW,
        due_date=datetime(2026, 8, 15, 0, 0, 0, tzinfo=timezone.utc),
        blocked_by=None,
        source_url="https://notion.so/completed",
        retrieved_at=datetime.now(timezone.utc),
    )


# ============================================================================
# CALCULATE_IS_ACTIVE TESTS
# ============================================================================


class TestCalculateIsActive:
    """Tests para calculate_is_active."""

    def test_pending_is_active(self):
        """Pendiente → active."""
        assert calculate_is_active(TaskStatus.PENDING) is True

    def test_in_progress_is_active(self):
        """En progreso → active."""
        assert calculate_is_active(TaskStatus.IN_PROGRESS) is True

    def test_blocked_is_active(self):
        """Bloqueada → active (IMPORTANTE)."""
        assert calculate_is_active(TaskStatus.BLOCKED) is True

    def test_completed_is_inactive(self):
        """Completada → inactive."""
        assert calculate_is_active(TaskStatus.COMPLETED) is False


# ============================================================================
# CALCULATE_IS_BLOCKED TESTS
# ============================================================================


class TestCalculateIsBlocked:
    """Tests para calculate_is_blocked."""

    def test_blocked_status_returns_true(self):
        """status=Bloqueada → is_blocked=true."""
        assert calculate_is_blocked(TaskStatus.BLOCKED) is True

    def test_pending_returns_false(self):
        """status=Pendiente → is_blocked=false."""
        assert calculate_is_blocked(TaskStatus.PENDING) is False

    def test_in_progress_returns_false(self):
        """status=En progreso → is_blocked=false."""
        assert calculate_is_blocked(TaskStatus.IN_PROGRESS) is False

    def test_completed_returns_false(self):
        """status=Completada → is_blocked=false."""
        assert calculate_is_blocked(TaskStatus.COMPLETED) is False


# ============================================================================
# CALCULATE_DAYS_TO_DUE TESTS
# ============================================================================


class TestCalculateDaysToDue:
    """Tests para calculate_days_to_due."""

    def test_due_date_null_returns_none(self, run_date):
        """due_date=null → days_to_due=None."""
        result = calculate_days_to_due(None, run_date)
        assert result is None

    def test_overdue_negative_days(self, run_date):
        """due_date < run_date → días negativos."""
        due_date = datetime(2026, 8, 27, 0, 0, 0, tzinfo=timezone.utc)
        result = calculate_days_to_due(due_date, run_date)
        assert result == -1

    def test_today_zero_days(self, run_date):
        """due_date == run_date → días = 0."""
        due_date = datetime(2026, 8, 28, 0, 0, 0, tzinfo=timezone.utc)
        result = calculate_days_to_due(due_date, run_date)
        assert result == 0

    def test_future_positive_days(self, run_date):
        """due_date > run_date → días positivos."""
        due_date = datetime(2026, 9, 4, 0, 0, 0, tzinfo=timezone.utc)
        result = calculate_days_to_due(due_date, run_date)
        assert result == 7

    def test_tomorrow_one_day(self, run_date):
        """due_date = tomorrow → 1 día."""
        due_date = datetime(2026, 8, 29, 0, 0, 0, tzinfo=timezone.utc)
        result = calculate_days_to_due(due_date, run_date)
        assert result == 1


# ============================================================================
# CLASSIFY_TEMPORAL_STATUS TESTS
# ============================================================================


class TestClassifyTemporalStatus:
    """Tests para classify_temporal_status."""

    def test_null_due_date_no_deadline(self, run_date):
        """due_date=null → NO_DEADLINE."""
        result = classify_temporal_status(None, run_date)
        assert result == TemporalStatus.NO_DEADLINE

    def test_overdue_before_today(self, run_date):
        """2026-08-27 < 2026-08-28 → OVERDUE."""
        due_date = datetime(2026, 8, 27, 0, 0, 0, tzinfo=timezone.utc)
        result = classify_temporal_status(due_date, run_date)
        assert result == TemporalStatus.OVERDUE

    def test_today_is_due_soon(self, run_date):
        """2026-08-28 (hoy) → DUE_SOON (no OVERDUE)."""
        due_date = datetime(2026, 8, 28, 0, 0, 0, tzinfo=timezone.utc)
        result = classify_temporal_status(due_date, run_date)
        assert result == TemporalStatus.DUE_SOON

    def test_tomorrow_is_due_soon(self, run_date):
        """2026-08-29 (mañana) → DUE_SOON."""
        due_date = datetime(2026, 8, 29, 0, 0, 0, tzinfo=timezone.utc)
        result = classify_temporal_status(due_date, run_date)
        assert result == TemporalStatus.DUE_SOON

    def test_seven_days_from_now_is_due_soon(self, run_date):
        """2026-09-04 (+7 días) → DUE_SOON (límite inclusivo)."""
        due_date = datetime(2026, 9, 4, 0, 0, 0, tzinfo=timezone.utc)
        result = classify_temporal_status(due_date, run_date)
        assert result == TemporalStatus.DUE_SOON

    def test_eight_days_from_now_is_normal(self, run_date):
        """2026-09-05 (+8 días) → NORMAL."""
        due_date = datetime(2026, 9, 5, 0, 0, 0, tzinfo=timezone.utc)
        result = classify_temporal_status(due_date, run_date)
        assert result == TemporalStatus.NORMAL


# ============================================================================
# CANONICALIZE_TASK TESTS
# ============================================================================


class TestCanonicalizeTask:
    """Tests para canonicalize_task."""

    def test_pending_task_canonicalization(self, task_pending, run_date):
        """Canonicalización de tarea Pendiente."""
        canonical = canonicalize_task(task_pending, run_date)
        assert canonical.task_id == "task-001"
        assert canonical.is_active is True
        assert canonical.is_blocked is False
        assert canonical.status == TaskStatus.PENDING
        assert canonical.temporal_status == TemporalStatus.DUE_SOON
        assert canonical.days_to_due == 7

    def test_blocked_task_canonicalization(self, task_blocked, run_date):
        """Canonicalización de tarea Bloqueada."""
        canonical = canonicalize_task(task_blocked, run_date)
        assert canonical.is_active is True  # Bloqueada es activa
        assert canonical.is_blocked is True
        assert canonical.temporal_status == TemporalStatus.NO_DEADLINE
        assert canonical.days_to_due is None
        assert canonical.blocked_by == "Espera aprobación"

    def test_completed_task_canonicalization(self, task_completed, run_date):
        """Canonicalización de tarea Completada."""
        canonical = canonicalize_task(task_completed, run_date)
        assert canonical.is_active is False
        assert canonical.is_blocked is False
        assert canonical.status == TaskStatus.COMPLETED
        assert canonical.temporal_status == TemporalStatus.OVERDUE
        assert canonical.days_to_due == -13

    def test_naive_run_date_rejected(self, task_pending):
        """run_date naive → rechazado."""
        naive_run_date = datetime(2026, 8, 28, 0, 0, 0)  # sin timezone
        with pytest.raises(ValueError) as exc_info:
            canonicalize_task(task_pending, naive_run_date)
        assert "timezone-aware" in str(exc_info.value)

    def test_pending_with_blocked_by_descriptive_text(self, run_date):
        """Pendiente con blocked_by no transforma mágicamente el status."""
        task = TaskFact(
            id="task-weird",
            title="Weird Task",
            status=TaskStatus.PENDING,
            priority=TaskPriority.MEDIUM,
            due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
            blocked_by="Falta dato del cliente",  # blocked_by es solo descriptivo
            source_url="https://notion.so/weird",
            retrieved_at=datetime.now(timezone.utc),
        )
        canonical = canonicalize_task(task, run_date)
        # is_blocked DEBE ser false porque status != Bloqueada
        assert canonical.is_blocked is False
        # blocked_by se mantiene tal cual (es descriptivo)
        assert canonical.blocked_by == "Falta dato del cliente"
        # is_active DEBE ser true porque status == Pendiente
        assert canonical.is_active is True


# ============================================================================
# CANONICALIZE_TASKS TESTS
# ============================================================================


class TestCanonicalizeTasksBatch:
    """Tests para canonicalize_tasks (lotes)."""

    def test_batch_of_mixed_statuses(self, run_date, task_pending, task_in_progress, task_blocked, task_completed):
        """Lote de 4 tareas con estados distintos."""
        tasks = [task_pending, task_in_progress, task_blocked, task_completed]
        canonicals = canonicalize_tasks(tasks, run_date)

        assert len(canonicals) == 4
        assert canonicals[0].is_active is True
        assert canonicals[1].is_active is True
        assert canonicals[2].is_active is True
        assert canonicals[3].is_active is False

    def test_duplicate_ids_rejected(self, run_date):
        """IDs duplicados en lote → rechazo."""
        task1 = TaskFact(
            id="duplicate-id",
            title="Task 1",
            status=TaskStatus.PENDING,
            priority=TaskPriority.HIGH,
            due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
            blocked_by=None,
            source_url="https://notion.so/1",
            retrieved_at=datetime.now(timezone.utc),
        )
        task2 = TaskFact(
            id="duplicate-id",  # mismo ID
            title="Task 2",
            status=TaskStatus.PENDING,
            priority=TaskPriority.HIGH,
            due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
            blocked_by=None,
            source_url="https://notion.so/2",
            retrieved_at=datetime.now(timezone.utc),
        )
        with pytest.raises(ValueError) as exc_info:
            canonicalize_tasks([task1, task2], run_date)
        assert "duplicados" in str(exc_info.value).lower()

    def test_naive_run_date_rejected(self, task_pending):
        """run_date naive en lote → rechazo."""
        naive_run_date = datetime(2026, 8, 28, 0, 0, 0)
        with pytest.raises(ValueError):
            canonicalize_tasks([task_pending], naive_run_date)


# ============================================================================
# FILTER_ACTIVE_TASKS TESTS
# ============================================================================


class TestFilterActiveTasks:
    """Tests para filter_active_tasks."""

    def test_filter_active_tasks(self, run_date, task_pending, task_in_progress, task_blocked, task_completed):
        """Filtrar solo tareas activas (Pendiente, En progreso, Bloqueada)."""
        tasks = [task_pending, task_in_progress, task_blocked, task_completed]
        canonicals = canonicalize_tasks(tasks, run_date)

        active = filter_active_tasks(canonicals)
        assert len(active) == 3
        assert all(tc.is_active for tc in active)
        assert not any(tc.status == TaskStatus.COMPLETED for tc in active)


# ============================================================================
# COUNTS TESTS
# ============================================================================


class TestCountFunctions:
    """Tests para count_active_tasks y count_inactive_tasks."""

    def test_count_active_and_inactive(self, run_date, task_pending, task_in_progress, task_blocked, task_completed):
        """Contar activas e inactivas."""
        tasks = [task_pending, task_in_progress, task_blocked, task_completed]
        canonicals = canonicalize_tasks(tasks, run_date)

        active_count = count_active_tasks(canonicals)
        inactive_count = count_inactive_tasks(canonicals)

        assert active_count == 3
        assert inactive_count == 1
        assert active_count + inactive_count == len(canonicals)


# ============================================================================
# E2E: 14-TASK BATCH TEST
# ============================================================================


class TestE2E14TaskBatch:
    """Test E2E con lote de 14 tareas: 12 activas + 2 completadas."""

    def test_14_task_batch_12_active_2_completed(self, run_date):
        """E2E: Lote de 14 tareas → 12 activas, 2 completadas."""
        # Crear 14 tareas: 12 activas (4 Pendiente, 4 En progreso, 4 Bloqueada) + 2 Completada
        tasks = []

        # 4 Pendiente (active)
        for i in range(4):
            tasks.append(
                TaskFact(
                    id=f"pending-{i}",
                    title=f"Pending {i}",
                    status=TaskStatus.PENDING,
                    priority=TaskPriority.HIGH,
                    due_date=datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc),
                    blocked_by=None,
                    source_url=f"https://notion.so/pending-{i}",
                    retrieved_at=datetime.now(timezone.utc),
                )
            )

        # 4 En progreso (active)
        for i in range(4):
            tasks.append(
                TaskFact(
                    id=f"inprogress-{i}",
                    title=f"In Progress {i}",
                    status=TaskStatus.IN_PROGRESS,
                    priority=TaskPriority.MEDIUM,
                    due_date=datetime(2026, 9, 2, 0, 0, 0, tzinfo=timezone.utc),
                    blocked_by=None,
                    source_url=f"https://notion.so/inprogress-{i}",
                    retrieved_at=datetime.now(timezone.utc),
                )
            )

        # 4 Bloqueada (active)
        for i in range(4):
            tasks.append(
                TaskFact(
                    id=f"blocked-{i}",
                    title=f"Blocked {i}",
                    status=TaskStatus.BLOCKED,
                    priority=TaskPriority.LOW,
                    due_date=None,
                    blocked_by=f"Blocker {i}",
                    source_url=f"https://notion.so/blocked-{i}",
                    retrieved_at=datetime.now(timezone.utc),
                )
            )

        # 2 Completada (inactive)
        for i in range(2):
            tasks.append(
                TaskFact(
                    id=f"completed-{i}",
                    title=f"Completed {i}",
                    status=TaskStatus.COMPLETED,
                    priority=TaskPriority.LOW,
                    due_date=datetime(2026, 8, 15, 0, 0, 0, tzinfo=timezone.utc),
                    blocked_by=None,
                    source_url=f"https://notion.so/completed-{i}",
                    retrieved_at=datetime.now(timezone.utc),
                )
            )

        # Procesar lote
        canonicals = canonicalize_tasks(tasks, run_date)

        # Validaciones
        assert len(canonicals) == 14
        active_count = count_active_tasks(canonicals)
        inactive_count = count_inactive_tasks(canonicals)

        assert active_count == 12, f"Expected 12 active tasks, got {active_count}"
        assert inactive_count == 2, f"Expected 2 inactive tasks, got {inactive_count}"

        # Verificar que 4 Pendiente estén activas
        pending_actives = [c for c in canonicals if c.status == TaskStatus.PENDING and c.is_active]
        assert len(pending_actives) == 4

        # Verificar que 4 En progreso estén activas
        inprogress_actives = [c for c in canonicals if c.status == TaskStatus.IN_PROGRESS and c.is_active]
        assert len(inprogress_actives) == 4

        # Verificar que 4 Bloqueada estén activas E bloqueadas
        blocked_actives = [c for c in canonicals if c.status == TaskStatus.BLOCKED and c.is_active and c.is_blocked]
        assert len(blocked_actives) == 4

        # Verificar que 2 Completada estén inactivas
        completed_inactives = [c for c in canonicals if c.status == TaskStatus.COMPLETED and not c.is_active]
        assert len(completed_inactives) == 2
