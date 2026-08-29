"""
Test fixtures: Real Notion data (2026-08-29) with errors detected.
"""

from __future__ import annotations

from src.domain.batch_summary import BatchSummary, PriorityCounts, RiskFlags, StatusCounts, TemporalCounts
from src.domain.task_analyst_contract import TaskCanonical

# === REAL TASK DATA FROM NOTION (2026-08-29) ===

TASK_CANONCALS_REAL = [
    TaskCanonical(
        task_id="T-01",
        title="Tarea A: Urgente vencida",
        status="Pendiente",
        priority="Urgente",
        due_date="2026-08-25",
        blocked_by=None,
        created_at="2026-08-28T22:20:16Z",
    ),
    TaskCanonical(
        task_id="T-02",
        title="Tarea B: Urgente próxima",
        status="Pendiente",
        priority="Urgente",
        due_date="2026-08-28",
        blocked_by=None,
        created_at="2026-08-28T22:23:02Z",
    ),
    TaskCanonical(
        task_id="T-03",
        title="Tarea C: Urgente normal",
        status="Pendiente",
        priority="Urgente",
        due_date="2026-09-10",
        blocked_by=None,
        created_at="2026-08-28T22:23:46Z",
    ),
    TaskCanonical(
        task_id="T-04",
        title="Tarea D: Alta vencida",
        status="Pendiente",
        priority="Alta",
        due_date="2026-08-26",
        blocked_by=None,
        created_at="2026-08-28T22:24:02Z",
    ),
    TaskCanonical(
        task_id="T-05",
        title="Tarea E: Alta sin fecha",
        status="Pendiente",
        priority="Alta",
        due_date=None,
        blocked_by=None,
        created_at="2026-08-28T22:24:02Z",
    ),
    TaskCanonical(
        task_id="T-06",
        title="Tarea F: Media próxima (desempate 1)",
        status="Pendiente",
        priority="Media",
        due_date="2026-08-31",
        blocked_by=None,
        created_at="2026-08-28T22:26:16Z",
    ),
    TaskCanonical(
        task_id="T-07",
        title="Tarea G: Media próxima (desempate 2)",
        status="Pendiente",
        priority="Media",
        due_date="2026-08-31",
        blocked_by=None,
        created_at="2026-08-28T22:26:29Z",
    ),
    TaskCanonical(
        task_id="T-08",
        title="Tarea H: Baja normal",
        status="Pendiente",
        priority="Baja",
        due_date="2026-09-05",
        blocked_by=None,
        created_at="2026-08-28T22:26:37Z",
    ),
    TaskCanonical(
        task_id="T-09",
        title="Tarea I: Media próxima",
        status="En progreso",
        priority="Media",
        due_date="2026-08-30",
        blocked_by=None,
        created_at="2026-08-28T22:26:46Z",
    ),
    TaskCanonical(
        task_id="T-10",
        title="Tarea J: Baja vencida",
        status="En progreso",
        priority="Baja",
        due_date="2026-08-20",
        blocked_by=None,
        created_at="2026-08-28T22:26:55Z",
    ),
    TaskCanonical(
        task_id="T-11",
        title="Tarea K: Bloqueada urgente",
        status="Bloqueada",
        priority="Urgente",
        due_date="2026-08-29",
        blocked_by="Espera aprobación",
        created_at="2026-08-28T22:31:05Z",
    ),
    TaskCanonical(
        task_id="T-12",
        title="Tarea L: Bloqueada alta",
        status="Bloqueada",
        priority="Alta",
        due_date=None,
        blocked_by="Falta dato del cliente",
        created_at="2026-08-28T22:31:08Z",
    ),
    TaskCanonical(
        task_id="T-13",
        title="Tarea Completada 1",
        status="Completada",
        priority="Alta",
        due_date="2026-08-20",
        blocked_by=None,
        created_at="2026-08-28T22:31:48Z",
    ),
    TaskCanonical(
        task_id="T-14",
        title="Tarea Completada 2",
        status="Completada",
        priority="Media",
        due_date=None,
        blocked_by=None,
        created_at="2026-08-28T22:31:57Z",
    ),
]


# === CORRECT BATCH SUMMARY ===

BATCH_SUMMARY_CORRECT = BatchSummary(
    total_tasks=14,
    active_tasks=12,
    completed_tasks=2,
    status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
    priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),  # Media=4, NOT 3
    temporal_counts=TemporalCounts(
        overdue_tasks=4,  # T-01(2026-08-25), T-02(2026-08-28), T-04(2026-08-26), T-10(2026-08-20) - all < 2026-08-29
        due_today=1,  # T-11(2026-08-29) only
        due_within_3_days=2,  # T-06, T-07(2026-08-31), T-09(2026-08-30)
        due_within_week=1,  # T-08(2026-09-05) is actually 7 days
        no_due_date=2,  # T-05, T-12
    ),
    risk_flags=RiskFlags(
        has_overdue_urgente=True,
        has_overdue_alta=True,
        has_blocked_urgente=True,
        has_due_today_urgente=True,
        completion_rate_below_20_percent=True,  # 2/14 = 14.29%
    ),
    generated_for_date="2026-08-29",
    source_data_source_id="collection://3ca173c9-dd54-8081-a2c9-000b8658aa89",
    record_count_from_query=15,
)


# === INCORRECT BATCH SUMMARY (ERROR 1: Media count) ===

BATCH_SUMMARY_ERROR_MEDIA_COUNT = BatchSummary(
    total_tasks=14,
    active_tasks=12,
    completed_tasks=2,
    status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
    priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=3, Baja=2),  # ✗ WRONG: Should be 4
    temporal_counts=TemporalCounts(
        overdue_tasks=3,
        due_today=2,
        due_within_3_days=3,
        due_within_week=2,
        no_due_date=2,
    ),
    risk_flags=RiskFlags(
        has_overdue_urgente=True,
        has_overdue_alta=True,
        has_blocked_urgente=True,
        has_due_today_urgente=True,
        completion_rate_below_20_percent=True,
    ),
    generated_for_date="2026-08-29",
    source_data_source_id="collection://3ca173c9-dd54-8081-a2c9-000b8658aa89",
    record_count_from_query=15,
)
# ERROR: priority_counts.Media=3 but should be 4 (T-06, T-07, T-09, T-14)


# === INCORRECT BATCH SUMMARY (ERROR 2: Temporal calc - overdue) ===

BATCH_SUMMARY_ERROR_TEMPORAL_DUE_TODAY = BatchSummary(
    total_tasks=14,
    active_tasks=12,
    completed_tasks=2,
    status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
    priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),
    temporal_counts=TemporalCounts(
        overdue_tasks=3,  # ✗ WRONG: Should be 4 (T-01, T-02, T-04, T-10 all < 2026-08-29)
        due_today=1,  # ✓ Correct: T-11 only
        due_within_3_days=2,
        due_within_week=1,
        no_due_date=2,
    ),
    risk_flags=RiskFlags(
        has_overdue_urgente=True,
        has_overdue_alta=True,
        has_blocked_urgente=True,
        has_due_today_urgente=True,
        completion_rate_below_20_percent=True,
    ),
    generated_for_date="2026-08-29",
    source_data_source_id="collection://3ca173c9-dd54-8081-a2c9-000b8658aa89",
    record_count_from_query=15,
)
# ERROR: overdue_tasks=3 but should be 4 (missing T-02)


# === INCORRECT BATCH SUMMARY (ERROR 3: Active vs total) ===

BATCH_SUMMARY_ERROR_ACTIVE_COUNT = BatchSummary(
    total_tasks=14,
    active_tasks=11,  # ✗ WRONG: Should be 12 (missing 1 active)
    completed_tasks=2,  # ✓ Correct
    # 11 + 2 = 13 ≠ 14 ← Invariant will fail
    status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
    priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),
    temporal_counts=TemporalCounts(
        overdue_tasks=4,
        due_today=1,
        due_within_3_days=2,
        due_within_week=1,
        no_due_date=2,
    ),
    risk_flags=RiskFlags(
        has_overdue_urgente=True,
        has_overdue_alta=True,
        has_blocked_urgente=True,
        has_due_today_urgente=True,
        completion_rate_below_20_percent=True,
    ),
    generated_for_date="2026-08-29",
    source_data_source_id="collection://3ca173c9-dd54-8081-a2c9-000b8658aa89",
    record_count_from_query=15,
)
# ERROR: active_tasks (11) + completed_tasks (2) = 13 ≠ total_tasks (14)


# === INCORRECT BATCH SUMMARY (ERROR 4: Completion rate) ===

BATCH_SUMMARY_ERROR_COMPLETION_RATE = BatchSummary(
    total_tasks=14,
    active_tasks=12,
    completed_tasks=2,
    status_counts=StatusCounts(Pendiente=8, En_progreso=2, Bloqueada=2, Completada=2),
    priority_counts=PriorityCounts(Urgente=4, Alta=4, Media=4, Baja=2),
    temporal_counts=TemporalCounts(
        overdue_tasks=3,
        due_today=2,
        due_within_3_days=3,
        due_within_week=2,
        no_due_date=2,
    ),
    risk_flags=RiskFlags(
        has_overdue_urgente=True,
        has_overdue_alta=True,
        has_blocked_urgente=True,
        has_due_today_urgente=True,
        completion_rate_below_20_percent=False,  # ✗ WRONG: 2/14 = 14.29%, IS below 20%
    ),
    generated_for_date="2026-08-29",
    source_data_source_id="collection://3ca173c9-dd54-8081-a2c9-000b8658aa89",
    record_count_from_query=15,
)
# ERROR: completion_rate_below_20_percent=False, but 2/14 = 14.29% < 20%
