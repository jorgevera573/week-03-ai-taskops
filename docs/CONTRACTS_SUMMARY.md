# Data Contracts Summary: Tabla Canónica

**Versión:** 2.0 (Final)  
**Vigencia:** A partir de 2026-08-29

---

## Contract Reference Table

| Contract | Producer | Consumer | Type | Key Fields |
|----------|----------|----------|------|-----------|
| **TaskFact** | Notion MCP | Deterministic Core | Deterministic | id, title, status, priority, due_date, blocked_by, source_url, retrieved_at |
| **TaskCanonical** | Deterministic Core | Task Analyst Agent | Deterministic | is_active, is_blocked, temporal_status, days_to_due |
| **TaskAnalysis** | Task Analyst Agent | Report Reviewer Agent | Probabilistic (LLM) | analysis_id, summary, risks[], recommendations[] (PER-BATCH, no task_id) |
| **ReviewResult** | Report Reviewer Agent | Post-validator | Probabilistic (LLM) | review_id, status (PASS\|FAIL), issues[], reviewed_task_ids[] |
| **ValidatedDecision** | Post-validator (Deterministic) | Gmail MCP | Deterministic | draft_allowed = schema_valid AND references_valid AND review_passed AND guardrails_valid |
| **HumanDecision** | Human-in-the-Loop | Audit Log | Deterministic | decision_id, draft_id, decision (ACCEPT\|REJECT\|EDIT), reviewed_at, reviewed_by |

---

## Authorization Rule

**ÚNICA autorización determinista:**

```
ValidatedDecision.draft_allowed = schema_valid AND references_valid AND review_passed AND guardrails_valid
```

**Lo que NO autoriza:**
- TaskAnalysis (es inferencia)
- ReviewResult (es evaluación)
- HumanDecision (es registro)

**Lo que SÍ autoriza:**
- ValidatedDecision.draft_allowed = true (fórmula booleana pura)

---

## Flujo Canónico

```
Notion
  ↓ read
TaskFact (id, title, status, priority, due_date, blocked_by, source_url, retrieved_at)
  ↓ enrich_deterministic
TaskCanonical (+ is_active, is_blocked, temporal_status, days_to_due)
  ↓ analyze_llm
TaskAnalysis (analysis_id, summary, risks[], recommendations[])
  ↓ review_llm
ReviewResult (review_id, status, issues[], reviewed_task_ids[])
  ↓ post_validate_deterministic
ValidatedDecision (draft_allowed = bool AND bool AND bool AND bool)
  ↓ IF draft_allowed = true:
Gmail MCP
  ↓ create_draft
DraftEmail (artefacto para humano)
  ↓ human_review
HumanDecision (draft_id, decision, reviewed_at, reviewed_by)
  ↓ 
[END - No automated send]
```

---

## Prohibited Terms (Eliminated Entirely)

✗ description  
✗ assignee  
✗ custom_fields  
✗ deadline (→ due_date)  
✗ urgency  
✗ complexity, complexity_estimate, complexity_reason  
✗ risk_level  
✗ category, categorías  
✗ reasoning, chain_of_thought, evidence  
✗ AUTO_APPROVE  
✗ recommendation (in ReviewResult)  
✗ tagged_inferences, confidence tags  
✗ escalation_required  
✗ uncertainty_level  
✗ approved_by, justification, modifications  

---

## Success Case

```
1. Notion: "Deploy module", Pendiente, Alta, due_date=2026-09-05
   ↓
2. TaskFact: ✓ All fields valid
   ↓
3. TaskCanonical: is_active=true, is_blocked=false, temporal_status="due-soon"
   ↓
4. TaskAnalysis: summary="...", risks=["rollback"], recommendations=[{action:"qa"}]
   ↓
5. ReviewResult: status="PASS", issues=[]
   ↓
6. ValidatedDecision:
   - schema_valid=true
   - references_valid=true
   - review_passed=true
   - guardrails_valid=true
   → draft_allowed = TRUE
   ↓
7. Gmail MCP creates draft
   ↓
8. Human reviews draft, decides ACCEPT
   ↓
9. HumanDecision recorded
   ↓
[End - User manually sends if desired]
```

---

## Failure Case

```
1. Notion: "Unclear", Bloqueada, Media, blocked_by=null
   ↓
2. TaskFact: ✓ Valid
   ↓
3. TaskCanonical: is_active=false, is_blocked=false
   [validation_error: "blocked_status_inconsistent"]
   ↓
4. TaskAnalysis: summary="...", risks=["inconsistent_status"]
   ↓
5. ReviewResult: status="FAIL", issues=["status_blocked_but_no_blocker"]
   ↓
6. ValidatedDecision:
   - review_passed=false
   → draft_allowed = FALSE
   ↓
7. NO Gmail draft created
   ↓
8. No HumanDecision (no draft to review)
   ↓
[End - Requires correction in Notion first]
```

---

## Boundaries & Validation

| Boundary | Produces | Consumes | Validation |
|----------|----------|----------|-----------|
| Notion ↔ Core | TaskFact | TaskFact | fields required, enums valid |
| Core ↔ Analyst | TaskCanonical | TaskCanonical | pure determinism verified |
| Analyst ↔ Reviewer | TaskAnalysis | TaskAnalysis | schema valid, refs exist |
| Reviewer ↔ Post-val | ReviewResult | ReviewResult | status coherent with issues |
| Post-val ↔ Gmail | ValidatedDecision | ValidatedDecision | boolean AND formula |
| Gmail ↔ Human | DraftEmail | DraftEmail | draft_id exists |

---

**Versión:** 2.0 Canónica  
**Última actualización:** 2026-08-29  
**Estado:** CONTRACT HYGIENE en revisión
