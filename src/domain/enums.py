"""Enumeraciones cerradas para contratos de datos."""

from __future__ import annotations

from enum import Enum


class TaskStatus(str, Enum):
    """Estado válido de una tarea en Notion."""

    PENDING = "Pendiente"
    IN_PROGRESS = "En progreso"
    BLOCKED = "Bloqueada"
    COMPLETED = "Completada"


class TaskPriority(str, Enum):
    """Prioridad válida de una tarea en Notion."""

    URGENT = "Urgente"
    HIGH = "Alta"
    MEDIUM = "Media"
    LOW = "Baja"


class TemporalStatus(str, Enum):
    """Estado temporal derivado de due_date en TaskCanonical."""

    OVERDUE = "overdue"
    DUE_SOON = "due-soon"
    NORMAL = "normal"
    NO_DEADLINE = "no-deadline"


class ReviewStatus(str, Enum):
    """Resultado de revisión en ReviewResult."""

    PASS = "PASS"
    FAIL = "FAIL"


class HumanDecisionType(str, Enum):
    """Decisión posible del humano sobre un draft."""

    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    EDIT = "EDIT"
