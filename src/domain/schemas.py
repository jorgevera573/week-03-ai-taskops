"""Schemas Pydantic v2 para contratos de datos canónicos."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

from .enums import (
    HumanDecisionType,
    ReviewStatus,
    TaskPriority,
    TaskStatus,
    TemporalStatus,
)
from .risk_contracts import RiskFinding


class TaskFact(BaseModel):
    """Hechos brutos leídos de Notion.

    Campos no modificables: frozen=True
    Sin campos adicionales: extra="forbid"
    """

    id: str = Field(..., min_length=1, description="Identificador único en Notion")
    title: str = Field(..., min_length=1, description="Título de la tarea")
    status: TaskStatus = Field(..., description="Estado: Pendiente|En progreso|Bloqueada|Completada")
    priority: TaskPriority = Field(..., description="Prioridad: Urgente|Alta|Media|Baja")
    due_date: Optional[datetime] = Field(None, description="Fecha límite (timezone-aware) o null")
    blocked_by: Optional[str] = Field(None, description="Descripción textual del impedimento o null")
    source_url: HttpUrl = Field(..., description="URL de la tarea en Notion")
    retrieved_at: datetime = Field(..., description="Timestamp de lectura desde Notion (timezone-aware)")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("due_date", "retrieved_at", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Rechaza timestamps naive."""
        if v is None:
            return None
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp debe ser timezone-aware")
        return v

    @field_validator("title", "blocked_by", mode="before")
    @classmethod
    def reject_empty_strings(cls, v: Optional[str]) -> Optional[str]:
        """Rechaza strings vacíos o whitespace-only."""
        if v is not None and isinstance(v, str) and not v.strip():
            raise ValueError("String no puede estar vacío o ser solo whitespace")
        return v


class TaskCanonical(BaseModel):
    """Hechos validados + derivados deterministas.

    Inmutable, sin campos adicionales.
    """

    task_id: str = Field(..., min_length=1, description="Referencia a TaskFact.id")
    title: str = Field(..., min_length=1)
    status: TaskStatus
    priority: TaskPriority
    due_date: Optional[datetime] = None
    blocked_by: Optional[str] = None
    source_url: HttpUrl
    is_active: bool = Field(..., description="true si status ∈ {Pendiente, En progreso, Bloqueada}")
    is_blocked: bool = Field(..., description="true si status == Bloqueada (no confundir con blocked_by)")
    temporal_status: TemporalStatus = Field(..., description="overdue|due-soon|normal|no-deadline")
    days_to_due: Optional[int] = Field(None, description="Días hasta due_date (null si no hay due_date)")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("due_date", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Rechaza timestamps naive."""
        if v is None:
            return None
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp debe ser timezone-aware")
        return v

    @model_validator(mode="after")
    def validate_is_active_consistency(self) -> TaskCanonical:
        """is_active debe coincidir con status ∈ {Pendiente, En progreso, Bloqueada}."""
        expected_is_active = self.status in (
            TaskStatus.PENDING,
            TaskStatus.IN_PROGRESS,
            TaskStatus.BLOCKED,
        )
        if self.is_active != expected_is_active:
            raise ValueError(
                f"is_active={self.is_active} pero status={self.status.value} (is_active debe ser {expected_is_active})"
            )
        return self

    @model_validator(mode="after")
    def validate_is_blocked_consistency(self) -> TaskCanonical:
        """is_blocked debe coincidir con status == Bloqueada.

        blocked_by es descripción textual del impedimento, no determina is_blocked.
        """
        expected_is_blocked = self.status == TaskStatus.BLOCKED
        if self.is_blocked != expected_is_blocked:
            raise ValueError(
                f"is_blocked={self.is_blocked} pero status={self.status.value} (is_blocked debe ser {expected_is_blocked})"
            )
        return self

    @model_validator(mode="after")
    def validate_temporal_status_consistency(self) -> TaskCanonical:
        """temporal_status y days_to_due deben ser consistentes."""
        if self.temporal_status == TemporalStatus.NO_DEADLINE:
            if self.due_date is not None or self.days_to_due is not None:
                raise ValueError("Si temporal_status=no-deadline, due_date y days_to_due deben ser null")
        else:
            if self.due_date is None or self.days_to_due is None:
                raise ValueError(
                    f"Si temporal_status={self.temporal_status.value}, due_date y days_to_due no pueden ser null"
                )
        return self


class Recommendation(BaseModel):
    """Recomendación dentro de TaskAnalysis."""

    task_id: str = Field(..., min_length=1, description="Referencia a TaskCanonical.task_id")
    action: str = Field(..., min_length=1, description="Ej: 'escalate-to-manager'")
    rationale: str = Field(..., min_length=1, description="Justificación de la recomendación")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("action", "rationale", mode="before")
    @classmethod
    def reject_empty_strings(cls, v: str) -> str:
        """Rechaza strings vacíos o whitespace-only."""
        if not v.strip():
            raise ValueError("String no puede estar vacío o ser solo whitespace")
        return v


class TaskAnalysis(BaseModel):
    """Análisis ejecutivo del Task Analyst Agent.

    Cardinality: PER-BATCH (análisis de todo TaskCanonical[], no de una tarea individual)
    Inmutable, sin campos adicionales.

    Nota: risk_findings utiliza RiskFinding struct para garantizar fidelidad.
          summary es narrativa ejecutiva solamente (sin ser fuente de métrica).
    """

    analysis_id: UUID = Field(default_factory=uuid4, description="UUID único del análisis")
    summary: str = Field(..., min_length=1, description="Resumen ejecutivo del lote (narrativa, no métrica)")
    risk_findings: list[RiskFinding] = Field(
        default_factory=list, description="Riesgos estructurados por tarea (RiskFinding[])"
    )
    recommendations: list[Recommendation] = Field(
        default_factory=list, description="Recomendaciones (ancladas a tareas específicas via task_id)"
    )
    agent_id: str = Field(..., min_length=1, description="Identificador del agente")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Cuándo se generó (timezone-aware)",
    )

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("timestamp", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v: datetime) -> datetime:
        """Rechaza timestamps naive."""
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp debe ser timezone-aware")
        return v

    @field_validator("summary", "agent_id", mode="before")
    @classmethod
    def reject_empty_strings(cls, v: str) -> str:
        """Rechaza strings vacíos."""
        if not v.strip():
            raise ValueError("String no puede estar vacío")
        return v


class ReviewResult(BaseModel):
    """Evaluación de coherencia del Report Reviewer Agent.

    Inmutable, sin campos adicionales.
    INVARIANTE: PASS → issues=[], FAIL → issues non-empty
    """

    review_id: UUID = Field(default_factory=uuid4, description="UUID único de la revisión")
    analysis_id: UUID = Field(..., description="Referencia a TaskAnalysis.analysis_id")
    status: ReviewStatus = Field(..., description="PASS | FAIL")
    issues: list[str] = Field(default_factory=list, description="Problemas encontrados (vacía si PASS)")
    reviewed_task_ids: list[str] = Field(..., description="IDs de tareas revisadas", min_length=1)
    reviewed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Cuándo se revisó (timezone-aware)",
    )
    reviewer_id: str = Field(..., min_length=1, description="Identificador del revisor")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("reviewed_at", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v: datetime) -> datetime:
        """Rechaza timestamps naive."""
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp debe ser timezone-aware")
        return v

    @field_validator("reviewer_id", mode="before")
    @classmethod
    def reject_empty_strings(cls, v: str) -> str:
        """Rechaza strings vacíos."""
        if not v.strip():
            raise ValueError("String no puede estar vacío")
        return v

    @model_validator(mode="after")
    def validate_status_consistency(self) -> ReviewResult:
        """PASS implica issues=[], FAIL implica issues non-empty."""
        if self.status == ReviewStatus.PASS:
            if self.issues:
                raise ValueError("Si status=PASS, issues debe estar vacía")
        elif self.status == ReviewStatus.FAIL and not self.issues:
            raise ValueError("Si status=FAIL, issues no puede estar vacía")
        return self


class ValidatedDecision(BaseModel):
    """Decisión determinista única de autorización.

    Cardinality: PER-BATCH (decisión ejecutiva del lote completo, no de una tarea)
    Inmutable, sin campos adicionales.
    draft_allowed derivable de 4 booleanos: no aceptar input directo.
    INVARIANTE: draft_allowed = schema_valid AND references_valid AND review_passed AND guardrails_valid
    """

    decision_id: UUID = Field(default_factory=uuid4, description="UUID único")
    analysis_id: UUID = Field(..., description="Referencia a TaskAnalysis.analysis_id")
    review_id: UUID = Field(..., description="Referencia a ReviewResult.review_id")
    schema_valid: bool = Field(..., description="¿TaskAnalysis schema es válido?")
    references_valid: bool = Field(..., description="¿Todas las referencias existen?")
    review_passed: bool = Field(..., description="¿ReviewResult.status = PASS?")
    guardrails_valid: bool = Field(..., description="¿No hay conflictos de reglas?")
    rejection_reasons: list[str] = Field(default_factory=list, description="Por qué draft_allowed=false")
    validated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Cuándo se validó (timezone-aware)",
    )

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("validated_at", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v: datetime) -> datetime:
        """Rechaza timestamps naive."""
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp debe ser timezone-aware")
        return v

    @property
    def draft_allowed(self) -> bool:
        """Derivado: NO es input, es propiedad calculada."""
        return self.schema_valid and self.references_valid and self.review_passed and self.guardrails_valid

    @model_validator(mode="after")
    def validate_rejection_reasons_consistency(self) -> ValidatedDecision:
        """Si draft_allowed=false, rejection_reasons debe no-empty.
        Si draft_allowed=true, rejection_reasons debe estar vacía."""
        if not self.draft_allowed:
            if not self.rejection_reasons:
                raise ValueError("Si draft_allowed=false, rejection_reasons debe no-empty")
        else:
            if self.rejection_reasons:
                raise ValueError("Si draft_allowed=true, rejection_reasons debe estar vacía")
        return self


class HumanDecision(BaseModel):
    """Decisión humana sobre un draft YA CREADO.

    Inmutable, sin campos adicionales.
    """

    decision_id: UUID = Field(default_factory=uuid4, description="UUID único")
    draft_id: str = Field(..., min_length=1, description="ID del draft en Gmail")
    decision: HumanDecisionType = Field(..., description="ACCEPT | REJECT | EDIT")
    reviewed_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Cuándo se revisó (timezone-aware)",
    )
    reviewed_by: str = Field(..., description="Email del humano (formato validable como email)")

    model_config = {"frozen": True, "extra": "forbid"}

    @field_validator("reviewed_at", mode="before")
    @classmethod
    def ensure_timezone_aware(cls, v: datetime) -> datetime:
        """Rechaza timestamps naive."""
        if isinstance(v, datetime) and v.tzinfo is None:
            raise ValueError("Timestamp debe ser timezone-aware")
        return v

    @field_validator("reviewed_by", mode="before")
    @classmethod
    def validate_email(cls, v: str) -> str:
        """Valida que sea un email básico."""
        if not v.strip():
            raise ValueError("Email no puede estar vacío")
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Email inválido")
        return v
