# Notion Input Adapter (Read-Only, v1.0)

**Role:** Translate raw Notion records to TaskFact[] without filtering or inference.

**Version:** 1.0 (fixtures local, MCP configuration prepared)

---

## Mapping: Notion → TaskFact

| Notion Field | TaskFact Field | Validation | Notes |
|--------------|---|---|---|
| Title | title | Non-empty, string | Required |
| Status | status | {Pendiente, En progreso, Bloqueada, Completada} | Enum strict |
| Priority | priority | {Urgente, Alta, Media, Baja} | Enum strict |
| Vence en | due_date | ISO8601 or null | Parse strictly, no inference |
| Bloqueada por | blocked_by | Text or null | Preserve literally, never interpret as task_id |
| Notion ID / URL | id, source_url | Non-empty | Must map to accessible ID |
| Retrieved At | retrieved_at | ISO8601 UTC | Explicit, never use datetime.now() |

---

## Input Validation

**All-or-nothing:**
- If ANY record is invalid, STOP entire batch
- Do not filter Completada before validation
- Do not infer missing values
- Do not normalize unknown enums

**Per-record validation:**
1. title: non-empty string
2. status: exact enum match
3. priority: exact enum match
4. due_date: valid ISO8601 or null
5. blocked_by: text or null
6. id: non-empty
7. source_url: valid URL

**Failure triggers STOP:**
- Invalid status enum → STOP
- Invalid priority enum → STOP
- Missing title → STOP
- Invalid due_date → STOP
- Missing id → STOP
- Any other schema violation → STOP

---

## MCP Allowlist (v1.0 configuration)

**Read-only calls only:**
- `mcp__notion__notion-search` (search database)
- `mcp__notion__notion-fetch` (get record)
- `mcp__notion__notion-query-data-sources` (query database)

**Prohibited:**
- Any write operation
- Any deletion
- Any schema modification
- `mcp__notion__notion-update-*`
- `mcp__notion__notion-create-*`
- `mcp__notion__notion-delete-*`

---

## Adapter Signature

```python
def notion_to_task_facts(
    notion_records: List[Dict],  # Raw Notion API response
    retrieved_at: datetime,  # Explicit timestamp (UTC)
    stop_on_error: bool = True,  # If False, collect errors; if True, raise
) -> Tuple[List[TaskFact], List[str]]:
    """
    Translate Notion records to TaskFact[].

    Returns:
        (task_facts, errors) where errors is empty if all valid,
        or contains validation errors if stop_on_error=False.
    """
```

---

## First Phase: Local Fixtures

Test with synthetic Notion-like records:

```python
def test_14_records_to_14_facts():
    """14 valid records → 14 TaskFact."""


def test_completada_validated_before_marking_inactive():
    """Completada passes validation, then Core marks is_active=false."""


def test_invalid_status_enum_stops_batch():
    """Unknown status → STOP entire batch."""


def test_invalid_priority_enum_stops_batch():
    """Unknown priority → STOP entire batch."""


def test_missing_title_stops_batch():
    """Empty/missing title → STOP."""


def test_invalid_due_date_stops_batch():
    """Malformed date → STOP."""


def test_blocked_by_preserved_literally():
    """blocked_by='Espera aprobación' stored as-is, never interpreted."""
```

---

## Second Phase: MCP Configuration (Prepared, Not Executed)

If fixtures all pass, prepare (but do NOT execute):

```python
# config/notion_config.py (prepared, not active)

NOTION_MCP_CONFIG = {
    "database_id": "<MCP Lab - Tareas Db ID>",
    "allowlist": [
        "mcp__notion__notion-search",
        "mcp__notion__notion-fetch",
        "mcp__notion__notion-query-data-sources",
    ],
    "denylist": [
        "mcp__notion__notion-update-*",
        "mcp__notion__notion-create-*",
        "mcp__notion__notion-delete-*",
    ],
    "read_only": True,
    "max_records": 100,
    "timeout_ms": 5000,
}

# To activate: requires explicit authorization
```

---

## Error Handling

**Validation errors stop the batch:**
- Never partial success
- Always collect all validation errors before returning
- Return ([], errors) if stop_on_error=True and any error

**No inference:**
- Missing values → error
- Unknown enum → error
- Malformed date → error
- Invalid URL → error

---

## No LLM

- Adapter is pure data translation
- No language model calls
- No heuristics for missing values
- No "smart" interpretation

---

## Retrieved_at Injection

```python
# Explicit, testable
retrieved_at = datetime(2026, 8, 29, 14, 30, 0, tzinfo=timezone.utc)
facts, errors = notion_to_task_facts(notion_records, retrieved_at)
```

Never:
```python
# Hidden datetime.now() call
retrieved_at = datetime.now(timezone.utc)  # ❌ Not injectable for tests
```

---

## Next Phase: v2.0

Will connect real MCP calls to this adapter:

```
MCP Lab - Tareas Db → mcp__notion__notion-query-data-sources → notion_to_task_facts() → TaskFact[]
```

For now: fixtures only.
