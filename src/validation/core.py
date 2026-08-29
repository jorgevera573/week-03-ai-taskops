"""Deterministic core: funciones puras sin LLM, sin MCP, sin agentes."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from src.domain import TaskCanonical, TaskFact, TaskStatus, TemporalStatus


def calculate_days_to_due(due_date: Optional[datetime], run_date: datetime) -> Optional[int]:
    """Calcula días hasta vencimiento.

    Args:
        due_date: Fecha de vencimiento (timezone-aware) o None
        run_date: Fecha actual (timezone-aware) para determinismo

    Returns:
        Días enteros hasta vencimiento (puede ser negativo si pasada)
        None si due_date es None
    """
    if due_date is None:
        return None

    # Asegurar timezone-aware
    if run_date.tzinfo is None:
        raise ValueError("run_date debe ser timezone-aware")

    delta = due_date.date() - run_date.date()
    return delta.days


def classify_temporal_status(due_date: Optional[datetime], run_date: datetime) -> TemporalStatus:
    """Clasifica estado temporal de la tarea.

    Regla:
    - due_date < run_date → OVERDUE
    - run_date <= due_date <= run_date + 7 días → DUE_SOON (hoy cuenta como due-soon)
    - due_date > run_date + 7 días → NORMAL
    - due_date = null → NO_DEADLINE

    Args:
        due_date: Fecha de vencimiento (timezone-aware) o None
        run_date: Fecha actual (timezone-aware)

    Returns:
        TemporalStatus clasificado
    """
    if due_date is None:
        return TemporalStatus.NO_DEADLINE

    if run_date.tzinfo is None:
        raise ValueError("run_date debe ser timezone-aware")

    days_until_due = calculate_days_to_due(due_date, run_date)

    if days_until_due is None:
        return TemporalStatus.NO_DEADLINE

    if days_until_due < 0:
        return TemporalStatus.OVERDUE

    if 0 <= days_until_due <= 7:
        return TemporalStatus.DUE_SOON

    return TemporalStatus.NORMAL


def calculate_is_active(status: TaskStatus) -> bool:
    """Calcula si la tarea está activa.

    Regla:
    - Pendiente, En progreso, Bloqueada → true
    - Completada → false

    Args:
        status: Estado de la tarea

    Returns:
        True si está activa
    """
    return status in (
        TaskStatus.PENDING,
        TaskStatus.IN_PROGRESS,
        TaskStatus.BLOCKED,
    )


def calculate_is_blocked(status: TaskStatus) -> bool:
    """Calcula si la tarea está bloqueada.

    Regla:
    - status = Bloqueada → true
    - otros → false

    blocked_by es información descriptiva del impedimento, no determina is_blocked.

    Args:
        status: Estado de la tarea

    Returns:
        True si está bloqueada
    """
    return status == TaskStatus.BLOCKED


def canonicalize_task(task_fact: TaskFact, run_date: datetime) -> TaskCanonical:
    """Transforma TaskFact en TaskCanonical aplicando lógica determinista.

    Args:
        task_fact: Hecho bruto de Notion
        run_date: Fecha actual (timezone-aware) para cálculos deterministas

    Returns:
        TaskCanonical enriquecido con campos derivados

    Raises:
        ValueError: Si run_date no es timezone-aware
    """
    if run_date.tzinfo is None:
        raise ValueError("run_date debe ser timezone-aware")

    days_to_due = calculate_days_to_due(task_fact.due_date, run_date)
    temporal_status = classify_temporal_status(task_fact.due_date, run_date)
    is_active = calculate_is_active(task_fact.status)
    is_blocked = calculate_is_blocked(task_fact.status)

    return TaskCanonical(
        task_id=task_fact.id,
        title=task_fact.title,
        status=task_fact.status,
        priority=task_fact.priority,
        due_date=task_fact.due_date,
        blocked_by=task_fact.blocked_by,
        source_url=task_fact.source_url,
        is_active=is_active,
        is_blocked=is_blocked,
        temporal_status=temporal_status,
        days_to_due=days_to_due,
    )


def canonicalize_tasks(task_facts: list[TaskFact], run_date: datetime) -> list[TaskCanonical]:
    """Transforma lista de TaskFact en TaskCanonical.

    Args:
        task_facts: Lista de hechos brutos
        run_date: Fecha actual (timezone-aware)

    Returns:
        Lista de TaskCanonical enriquecidos

    Raises:
        ValueError: Si hay IDs duplicados en el lote
        ValueError: Si run_date no es timezone-aware
    """
    if run_date.tzinfo is None:
        raise ValueError("run_date debe ser timezone-aware")

    # Validar IDs únicos
    ids = [tf.id for tf in task_facts]
    if len(ids) != len(set(ids)):
        duplicates = [id_ for id_ in ids if ids.count(id_) > 1]
        raise ValueError(f"IDs duplicados en lote: {set(duplicates)}")

    return [canonicalize_task(tf, run_date) for tf in task_facts]


def filter_active_tasks(canonical_tasks: list[TaskCanonical]) -> list[TaskCanonical]:
    """Filtra solo tareas activas.

    Args:
        canonical_tasks: Lista de tareas canónicas

    Returns:
        Subtareas con is_active=true
    """
    return [tc for tc in canonical_tasks if tc.is_active]


def count_active_tasks(canonical_tasks: list[TaskCanonical]) -> int:
    """Cuenta tareas activas.

    Args:
        canonical_tasks: Lista de tareas canónicas

    Returns:
        Cantidad de tareas activas
    """
    return len(filter_active_tasks(canonical_tasks))


def count_inactive_tasks(canonical_tasks: list[TaskCanonical]) -> int:
    """Cuenta tareas inactivas.

    Args:
        canonical_tasks: Lista de tareas canónicas

    Returns:
        Cantidad de tareas inactivas
    """
    return len([tc for tc in canonical_tasks if not tc.is_active])
