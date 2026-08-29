# Post-Validation Deterministic: Test Report

**Fecha:** 2026-08-29  
**Framework:** Pytest 8.4.2  
**Python:** 3.9.7

---

## Test Execution Summary

```
============================= test session starts =============================
platform win32 -- Python 3.9.7, pytest-8.4.2, pluggy-1.6.0
collecting ... collected 13 items

============================= 13 passed in 0.31s ==============================
```

**Total Tests:** 13  
**Passed:** 13  
**Failed:** 0  
**Success Rate:** 100%

---

## Validation Scenario Matrix

| Scenario | schema_valid | references_valid | review_passed | guardrails_valid | draft_allowed | Status |
|---|---|---|---|---|---|---|
| **Happy Path** | ✅ true | ✅ true | ✅ true | ✅ true | ✅ true | ✅ PASS |
| **Rec references T-99** | ✅ true | ❌ false | ✅ true | ✅ true | ❌ false | ✅ PASS |
| **Reviewer refs nonexistent** | ✅ true | ❌ false | ✅ true | ✅ true | ❌ false | ✅ PASS |
| **analysis_id mismatch** | ✅ true | ❌ false | ✅ true | ✅ true | ❌ false | ✅ PASS |
| **Review FAIL** | ✅ true | ✅ true | ❌ false | ✅ true | ❌ false | ✅ PASS |
| **Rec on Completed** | ✅ true | ✅ true | ✅ true | ❌ false | ❌ false | ✅ PASS |
| **Canonical duplicates** | ✅ true | ✅ true | ✅ true | ❌ false | ❌ false | ✅ PASS |
| **reviewed_ids duplicates** | ✅ true | ✅ true | ✅ true | ❌ false | ❌ false | ✅ PASS |
| **Contradictory actions** | ✅ true | ✅ true | ✅ true | ❌ false | ❌ false | ✅ PASS |
| **Multiple failures** | ✅ true | ❌ false | ❌ false | ❌ false | ❌ false | ✅ PASS |
| **Cannot force draft_allowed** | ✅ true | ✅ true | ❌ false | ✅ true | ❌ false | ✅ PASS |
| **Naive timestamp rejected** | — | — | — | — | — | ✅ PASS (ValueError) |
| **Scenario matrix** | Mixed | Mixed | Mixed | Mixed | Mixed | ✅ PASS |

---

## Test Breakdown by Category

### Happy Path (1 test)
- ✅ All checks pass → draft_allowed=true

### References Validation (3 tests)
- ✅ Recommendation references nonexistent task → references_valid=false
- ✅ ReviewResult.reviewed_task_ids references nonexistent → references_valid=false
- ✅ ReviewResult.analysis_id != TaskAnalysis.analysis_id → references_valid=false

### Review Passed (1 test)
- ✅ ReviewResult.status = FAIL → review_passed=false, draft_allowed=false

### Guardrails Validation (4 tests)
- ✅ Recommendation references Completed task → guardrails_valid=false
- ✅ Duplicate IDs in canonical → guardrails_valid=false
- ✅ Duplicate reviewed_task_ids → guardrails_valid=false
- ✅ Contradictory actions (approve + reject) → guardrails_valid=false

### Multiple Failures (1 test)
- ✅ Multiple failures simultaneously → all rejection_reasons preserved

### Immutability (1 test)
- ✅ Cannot manually force draft_allowed=true (derived property)

### Timezone Validation (1 test)
- ✅ Naive timestamp → ValueError

### Scenario Matrix (1 test)
- ✅ Multiple scenarios validated

---

## Validation Logic Implemented

### schema_valid Check
```
schema_valid = true IF:
  - TaskAnalysis has required fields (task_id, summary)
  - ReviewResult has required fields (analysis_id, status)
```

### references_valid Check
```
references_valid = true IF:
  - ALL Recommendation.task_id ∈ canonical_task_ids
  - ALL ReviewResult.reviewed_task_ids ∈ canonical_task_ids
  - ReviewResult.analysis_id == TaskAnalysis.analysis_id
```

### review_passed Check
```
review_passed = true IF:
  - ReviewResult.status == PASS
```

### guardrails_valid Check
```
guardrails_valid = true IF:
  - NO recommendation references Completed task
  - NO duplicate task_ids in canonical
  - NO duplicate reviewed_task_ids
  - NO contradictory actions on same task
```

### draft_allowed Derivation
```
draft_allowed = schema_valid AND 
                references_valid AND 
                review_passed AND 
                guardrails_valid
```

**IMMUTABLE:** draft_allowed cannot be set manually. It's always derived.

---

## Rejection Reasons (Deterministic)

Each failure generates explicit, reproducible reason codes:

| Failure | Reason Code | Example |
|---------|---|---|
| Missing Recommendation task | `REFERENCE_MISSING_TASK:task-id` | `REFERENCE_MISSING_TASK:task-099` |
| Missing reviewed task | `REFERENCE_MISSING_REVIEWED_TASK:task-id` | `REFERENCE_MISSING_REVIEWED_TASK:task-999` |
| Analysis ID mismatch | `REFERENCE_ANALYSIS_MISMATCH` | `REFERENCE_ANALYSIS_MISMATCH` |
| Review failed | `REVIEW_FAILED:status` | `REVIEW_FAILED:FAIL` |
| Rec on completed | `GUARDRAIL_RECOMMENDATION_ON_COMPLETED:task-id` | `GUARDRAIL_RECOMMENDATION_ON_COMPLETED:task-completed` |
| Duplicate canonical IDs | `GUARDRAIL_DUPLICATE_CANONICAL_IDS:ids` | `GUARDRAIL_DUPLICATE_CANONICAL_IDS:task-001` |
| Duplicate reviewed IDs | `GUARDRAIL_DUPLICATE_REVIEWED_IDS:ids` | `GUARDRAIL_DUPLICATE_REVIEWED_IDS:task-001` |
| Contradictory actions | `GUARDRAIL_CONTRADICTORY_ACTIONS:task:action1:action2` | `GUARDRAIL_CONTRADICTORY_ACTIONS:task-001:approve:reject` |

---

## Code Metrics

**Files Created:**
- src/validation/post_validator.py (176 lines)
- tests/test_post_validation.py (487 lines)

**Total Post-Validator Code:** 176 lines  
**Total Test Code:** 487 lines  
**Test:Code Ratio:** 2.77:1

---

## Key Design Decisions

✅ **Pure functions:** No side effects, no datetime.now()  
✅ **Explicit parameters:** run_date always explicit  
✅ **Deterministic rejection reasons:** Codes not messages  
✅ **Immutable draft_allowed:** Property, not input field  
✅ **No LLM:** Pure structural validation only  
✅ **No MCP:** No external calls  
✅ **Timezone-aware:** Validated at entry  
✅ **All failures preserved:** Multiple rejection_reasons collected  

---

## Integration with Contracts

```
Input: TaskCanonical[] + TaskAnalysis + ReviewResult
       ↓
post_validate()
       ↓
Output: ValidatedDecision
        - schema_valid (boolean)
        - references_valid (boolean)
        - review_passed (boolean)
        - guardrails_valid (boolean)
        - draft_allowed = derived property
        - rejection_reasons[] (codes)
        - validated_at (timestamp)
```

---

## Next Phase: Human-in-the-Loop (NOT Implemented Yet)

Once POST-VALIDATION GATE: PASS, implement:

1. Present ValidatedDecision to human
2. Human reviews tagged confidences (if applicable)
3. Human decides: APPROVE | REJECT | MODIFY
4. Human creates HumanDecision record

**Not in scope:** Agentes, MCP, Gmail, Notion, Orquestador

---

**Report Generated:** 2026-08-29  
**Test Framework:** pytest 8.4.2  
**Result:** ✅ ALL TESTS PASSED (13/13)  
**Determinism:** 100% (pure functions, no datetime.now())
