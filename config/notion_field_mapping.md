# Notion → TaskFact Field Mapping

**Status:** PREPARED (MCP Lab - Tareas Db not yet connected)

---

## Field Mapping Reference

| Notion Field | Notion Type | TaskFact Field | Python Type | Validation |
|--------------|-------------|---|---|---|
| Title | text | title | str | Non-empty |
| Status | select | status | TaskStatus enum | {Pendiente, En progreso, Bloqueada, Completada} |
| Priority | select | priority | TaskPriority enum | {Urgente, Alta, Media, Baja} |
| Vence en | date | due_date | datetime \| None | ISO8601 or null, timezone-aware |
| Bloqueada por | text | blocked_by | str \| None | Literal text, never interpreted |
| ID (Notion) | database row id | id | str | Non-empty |
| URL | (constructed) | source_url | str | Valid URL |
| Retrieved At | (injected) | retrieved_at | datetime | Explicit UTC timestamp |

---

## Validation Rules (All-or-Nothing)

1. **title**: Non-empty string
2. **status**: Exact enum match (no fuzzy matching)
3. **priority**: Exact enum match
4. **due_date**: ISO8601 (with Z→+00:00 conversion for Python 3.9) or null
5. **blocked_by**: Text or null (never validate as reference)
6. **id**: Non-empty unique identifier
7. **source_url**: Valid HTTP/HTTPS URL
8. **retrieved_at**: Explicit UTC datetime (never hidden datetime.now())

---

## Filtering and Inference

**What happens:**
- ✓ Completada records ARE included (no filtering)
- ✓ blocked_by text preserved as-is
- ✓ timezone-aware dates enforced
- ✓ All-or-nothing batch validation

**What does NOT happen:**
- ✗ No filtering by status
- ✗ No inference of missing values
- ✗ No fuzzy enum matching
- ✗ No timezone inference

---

## MCP Lab - Tareas Db Fields (Prepared Mapping)

When connected to real database, expect:

```
Notion Database: "MCP Lab - Tareas Db"
├── Title (text) → TaskFact.title
├── Status (select: Pendiente, En progreso, Bloqueada, Completada) → TaskFact.status
├── Priority (select: Urgente, Alta, Media, Baja) → TaskFact.priority
├── Vence en (date) → TaskFact.due_date
├── Bloqueada por (text) → TaskFact.blocked_by
└── ID (row id) → TaskFact.id, TaskFact.source_url
```

---

## Test Fixtures (Local Phase)

**14 valid records cover:**
- ✓ All 4 statuses (Pendiente, En progreso, Bloqueada, Completada)
- ✓ All 4 priorities (Urgente, Alta, Media, Baja)
- ✓ Mixed due_date (some with dates, some null)
- ✓ blocked_by text preservation
- ✓ URL validation

**Error scenarios covered:**
- ✓ Invalid status → STOP
- ✓ Invalid priority → STOP
- ✓ Missing title → STOP
- ✓ Invalid due_date → STOP
- ✓ No partial success on batch error

---

## Activation Steps (Phase 2)

When authorization granted:

1. Get "MCP Lab - Tareas Db" database ID from MCP
2. Call `activate_mcp_integration(database_id)`
3. Query via `mcp__notion__notion-query-data-sources`
4. Pass records to `notion_to_task_facts()`
5. Feed TaskFact[] to deterministic core

No modifications to adapter signature or validation logic.

---

## Blocked By Semantics

**Example:** "Bloqueada por: Espera aprobación del cliente"

- NOT a task reference
- NOT interpreted by code
- Stored literally in TaskFact.blocked_by
- Displayed in UI as-is
- Core marks is_blocked=true (from status==Bloqueada)

---

## No Hidden datetime.now()

**Current (local phase):**
```python
retrieved_at = datetime(2026, 8, 29, 14, 30, 0, tzinfo=timezone.utc)
facts, errors = notion_to_task_facts(records, retrieved_at)
```

**Phase 2 (MCP phase):**
```python
retrieved_at = datetime.now(timezone.utc)  # Explicit, still injectable
facts, errors = notion_to_task_facts(mcp_records, retrieved_at)
```

Never internal hidden `datetime.now()` calls.
