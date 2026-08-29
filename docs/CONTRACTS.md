# Data Contracts: AI TaskOps v1

## Pydantic v2 Validation

### TaskCanonical (Source Fact)
- frozen=True: No modifications after creation
- extra="forbid": Reject unexpected fields
- Validators: datetime parsing, enum validation
- Garantía: Fidelidad a Notion

### BatchSummary (Deterministic)
- frozen=True
- extra="forbid"
- Invariantes validadas:
  * active_tasks + completed_tasks == total_tasks
  * status_counts.total == total_tasks
  * priority_counts.total == total_tasks

### TaskAnalysis (Agent Output)
- frozen=True: Immutable after LLM generation
- extra="forbid": No unexpected fields
- analysis_id: UUID (must match review)
- risk_findings: List[RiskFinding]
- reasoning: No numeric claims validator

### ReviewResult (Agent Output)
- frozen=True
- extra="forbid"
- analysis_id: UUID (MUST == TaskAnalysis.analysis_id)
- status: ReviewStatus enum (COHERENT, PASS, FAIL, INCOHERENT)
- reviewed_task_ids: List[str] (no duplicates validated)

### ValidatedDecision (Validation Output)
- Immutable
- schema_valid, references_valid, review_passed, guardrails_valid
- draft_allowed = AND(all bools)
- rejection_reasons: List[str] (accumulated)

## Validation Rules

1. Schema: All required fields present
2. References: All task_ids exist in source
3. Analysis ID: analysis.analysis_id == review.analysis_id
4. Review Status: status in {COHERENT, PASS, FAIL}
5. Guardrails:
   - No duplicates in reviewed_task_ids
   - No contradictory actions on same task
   - No recommendations on completed tasks
   - No duplicates in risk/recommendation ids

---

**AI TaskOps v1 (2026-08-29)**
