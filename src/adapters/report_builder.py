"""Report Builder: Deterministic draft generation from validated analysis.

Consumes:
- BatchSummary (pre-calculated metrics)
- TaskAnalysis (analyst output)
- ValidatedDecision (gate decision)

Produces:
- DraftRequest (if draft_allowed=true)

Constraint: NO metric recalculation. NO temporal math in prose.
All facts come from BatchSummary or TaskAnalysis, not LLM derivation.
"""

from __future__ import annotations

from typing import Optional

from src.domain import TaskAnalysis
from src.domain.batch_summary import BatchSummary
from src.domain.draft_contracts import DraftRequest


class ReportBuilder:
    """Builds deterministic draft from analysis + validation."""

    def __init__(self, batch_summary: BatchSummary, task_analysis: TaskAnalysis, draft_allowed: bool):
        """Initialize with immutable inputs."""
        self.batch_summary = batch_summary
        self.task_analysis = task_analysis
        self.draft_allowed = draft_allowed

    def build(self) -> Optional[DraftRequest]:
        """
        Build DraftRequest if draft_allowed=true.
        Return None if draft_allowed=false (STOP condition).

        Facts sourced ONLY from:
        - BatchSummary.status_counts
        - BatchSummary.priority_counts
        - BatchSummary.temporal_counts
        - TaskAnalysis.summary
        - TaskAnalysis.risk_findings[]
        - TaskAnalysis.recommendations[]

        NO recalculation of metrics.
        """
        if not self.draft_allowed:
            # STOP: gate rejected
            return None

        # Build subject (deterministic, from facts)
        subject = self._build_subject()

        # Build body (deterministic, from facts)
        body = self._build_body()

        # V1: empty recipients
        to = []

        return DraftRequest(subject=subject, body=body, to=to)

    def _build_subject(self) -> str:
        """Subject from BatchSummary facts (no recalc)."""
        return f"Task Analysis Report - {self.batch_summary.total_tasks} tasks, {self.batch_summary.completed_tasks} completed"

    def _build_body(self) -> str:
        """Body from BatchSummary + TaskAnalysis (no recalc)."""
        lines = []

        lines.append("=== BATCH SUMMARY ===\n")
        lines.append(f"Total Tasks: {self.batch_summary.total_tasks}")
        lines.append(f"Active Tasks: {self.batch_summary.active_tasks}")
        lines.append(f"Completed Tasks: {self.batch_summary.completed_tasks}")
        lines.append("")

        lines.append("Status Distribution:")
        lines.append(f"  Pendiente: {self.batch_summary.status_counts.Pendiente}")
        lines.append(f"  En progreso: {self.batch_summary.status_counts.En_progreso}")
        lines.append(f"  Bloqueada: {self.batch_summary.status_counts.Bloqueada}")
        lines.append(f"  Completada: {self.batch_summary.status_counts.Completada}")
        lines.append("")

        lines.append("Priority Distribution:")
        lines.append(f"  Urgente: {self.batch_summary.priority_counts.Urgente}")
        lines.append(f"  Alta: {self.batch_summary.priority_counts.Alta}")
        lines.append(f"  Media: {self.batch_summary.priority_counts.Media}")
        lines.append(f"  Baja: {self.batch_summary.priority_counts.Baja}")
        lines.append("")

        lines.append("Temporal Status:")
        lines.append(f"  Overdue Tasks: {self.batch_summary.temporal_counts.overdue_tasks}")
        lines.append(f"  Due Today: {self.batch_summary.temporal_counts.due_today}")
        lines.append(f"  Due Within 3 Days: {self.batch_summary.temporal_counts.due_within_3_days}")
        lines.append("")

        # Executive summary (analyst prose, no recalc)
        lines.append("=== EXECUTIVE SUMMARY ===\n")
        lines.append(self.task_analysis.summary)
        lines.append("")

        # Risk findings (from analyst, with task_id)
        if self.task_analysis.risk_findings:
            lines.append("=== RISK FINDINGS ===\n")
            for risk in self.task_analysis.risk_findings:
                lines.append(f"  [{risk.task_id}] {risk.risk_type}: {risk.rationale}")
            lines.append("")

        # Recommendations (from analyst, with task_id)
        if self.task_analysis.recommendations:
            lines.append("=== RECOMMENDATIONS ===\n")
            for rec in self.task_analysis.recommendations:
                lines.append(f"  [{rec.task_id}] {rec.action}: {rec.rationale}")
            lines.append("")

        lines.append("=== METHODOLOGY ===")
        lines.append("This report contains:")
        lines.append("  - Deterministic metrics from BatchSummary (pre-validated)")
        lines.append("  - Risk findings identified by Task Analyst (inferential)")
        lines.append("  - Recommendations from Task Analyst (inferential)")
        lines.append("  - No metric recalculation in report generation")
        lines.append("")

        return "\n".join(lines)
