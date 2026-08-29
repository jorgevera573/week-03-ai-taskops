# Task Orchestrator (Local, v1.0)

**Role:** Coordinate the handoff chain without executing analysis or review itself.

**Version:** 1.0 (local, no MCP)

---

## Input Contract

```
canonical_tasks: TaskCanonical[]
analyst_callable: Callable[[TaskCanonical[]], TaskAnalysis]
reviewer_callable: Callable[[TaskCanonical[], TaskAnalysis], ReviewResult]
config: OrchestratorConfig
```

**OrchestratorConfig:**
```python
max_iterations: int (default: 3)
max_handoffs: int (default: 10)
```

---

## Output Contract

```
ValidatedDecision (if draft_allowed=true)
OR
RunState (if any stop condition triggered)
```

---

## Run State

Minimal operational state:

```python
run_id: UUID
run_timestamp: datetime(UTC)
canonical_count: int
analyst_status: str(PENDING | SUCCESS | FAILURE)
analysis_id: UUID | None
reviewer_status: str(PENDING | SUCCESS | FAILURE)
review_id: UUID | None
post_validation_status: str(PENDING | SUCCESS | FAILURE)
draft_allowed: bool | None
handoff_count: int
iteration_count: int
final_status: str
errors: List[str]
```

---

## Final States

- **READY_FOR_DRAFT**: draft_allowed=true, ready for Gmail
- **STOP_ANALYST_FAILURE**: Analyst returned error
- **STOP_REVIEW_FAILURE**: Reviewer returned error
- **STOP_POST_VALIDATION**: Post-validator rejected (draft_allowed=false)
- **STOP_ITERATION_LIMIT**: Exceeded max_iterations
- **STOP_HANDOFF_LIMIT**: Exceeded max_handoffs

---

## Orchestration Logic

```
1. Initialize RunState
2. Fetch/validate TaskCanonical[]
3. Loop (while iteration_count < max_iterations):
   a. Call analyst_callable(canonical_tasks)
      - If error → STOP_ANALYST_FAILURE
      - Store analysis_id
      - Increment handoff_count
   b. Call reviewer_callable(canonical_tasks, analysis)
      - If error → STOP_REVIEW_FAILURE
      - Store review_id
      - Increment handoff_count
   c. Call post_validate(canonical_tasks, analysis, review)
      - Determine draft_allowed
      - If draft_allowed=true → return ValidatedDecision + READY_FOR_DRAFT
      - If draft_allowed=false → STOP_POST_VALIDATION
   d. Increment iteration_count
4. If loop exits: STOP_ITERATION_LIMIT
5. If handoff_count > max_handoffs: STOP_HANDOFF_LIMIT
```

---

## Guarantees

- ✅ Does NOT recalculate deterministic rules
- ✅ Does NOT modify TaskCanonical
- ✅ Does NOT produce analysis itself
- ✅ Does NOT produce review itself
- ✅ Does NOT bypass Reviewer
- ✅ Does NOT bypass Post-Validator
- ✅ Does NOT set draft_allowed directly
- ✅ Does NOT use Notion/Gmail MCP
- ✅ Delegates analysis and review explicitly
- ✅ Preserves analysis_id and review_id
- ✅ Respects post-validator's final decision
- ✅ Logs all handoffs and iterations
- ✅ Configurable limits

---

## Adapter Pattern (for testing)

Orchestrator accepts callables, not real agents:

```python
def analyst_adapter(canonical_tasks: List[TaskCanonical]) -> TaskAnalysis:
    """Mock analyst that returns a fixture."""
    return TaskAnalysis(...)


def reviewer_adapter(canonical_tasks: List[TaskCanonical], analysis: TaskAnalysis) -> ReviewResult:
    """Mock reviewer that returns a fixture."""
    return ReviewResult(...)


orchestrator = TaskOrchestrator(
    analyst=analyst_adapter, reviewer=reviewer_adapter, config=OrchestratorConfig(max_iterations=3, max_handoffs=10)
)
```

---

## Error Handling

- Analyst errors → immediate STOP_ANALYST_FAILURE
- Reviewer errors → immediate STOP_REVIEW_FAILURE
- Post-validator rejects → STOP_POST_VALIDATION (draft_allowed=false)
- Limit breaches → STOP_*_LIMIT
- All errors logged in RunState.errors[]

---

## No MCP

- No Notion reads
- No Gmail writes
- No external calls
- No async operations (v1.0 is sync)
- Ready to add MCP wrapper in v2.0

---

## Next Agent: v2.0

Will wrap Analyst/Reviewer as actual Claude agents with MCP support.
