# Contract Consistency Check v2 - Documental

**Fecha:** 2026-08-29  
**Versión:** 2 (post-correcciones de especificaciones)

---

## ✅ Verificación 1: Sin Campos Hipotéticos

### TaskFact
**Campos definidos:**
- id ✓ (Notion ID)
- title ✓ (Notion Title)
- status ✓ (Notion Status select)
- priority ✓ (Notion Priority select)
- due_date ✓ (Notion Date)
- blocked_by ✓ (Notion Text field - descripción textual del impedimento)
- source_url ✓ (Notion URL)
- retrieved_at ✓ (Metadata)

**Campos ELIMINADOS:**
- ~~description~~ (no es hecho verificable, es interpretable)
- ~~assignee~~ (no relevante en current design)
- ~~custom_fields~~ (solo campos específicos arriba)
- ~~last_sync, sync_checksum~~ (simplificado)

**Resultado:** ✅ PASS - Solo campos Notion reales

---

### TaskCanonical
**Campos definidos:**
- task_id ✓ (ref a TaskFact.id)
- title, status, priority, due_date, blocked_by, source_url ✓ (de TaskFact)
- is_active ✓ (derivado: status ∈ {Pendiente, En progreso})
- is_blocked ✓ (derivado: blocked_by IS NOT NULL)
- temporal_status ✓ (derivado: overdue | due-soon | normal | no-deadline)
- days_to_due ✓ (derivado: ceil((due_date - today) / 86400))
- validation_errors ✓ (errores deterministas detectados)

**Campos ELIMINADOS:**
- ~~complexity_estimate~~ (requiere inferencia)
- ~~complexity_reason~~ (requiere inferencia)
- ~~urgency~~ (requiere inferencia o regla de negocio no definida)
- ~~anomalies~~ (reemplazado por validation_errors)
- ~~ready_for_analysis~~ (implícito: validation_errors.empty())
- ~~riesgo, categoría, recomendaciones~~ (eso es TaskAnalysis)

**Resultado:** ✅ PASS - Solo determinístico, sin inferencia

---

### TaskAnalysis
**Campos definidos:**
- analysis_id ✓ (UUID)
- task_id ✓ (ref)
- summary ✓ (LLM inference)
- risks[] ✓ (LLM inference)
- recommendations[] ✓ (LLM inference)
  - Cada uno: task_id, action, rationale
- agent_id ✓ (metadata)
- timestamp ✓ (metadata)

**Campos ELIMINADOS:**
- ~~risk_level~~ (enum, simplificado a risks[])
- ~~risk_reason~~ (parte de rationale en recomendación)
- ~~risk_evidence~~ (simplificado)
- ~~category~~ (se puede incluir en summary)
- ~~category_confidence~~ (no se incluye)
- ~~reasoning~~ (NO "traza completa de pensamiento")
- ~~chain_of_thought~~ (eliminado)
- ~~model_version~~ (no necesario)

**Resultado:** ✅ PASS - Solo inferencias, sin chain-of-thought

---

### ReviewResult
**Campos definidos:**
- review_id ✓ (UUID)
- analysis_id ✓ (ref)
- status ✓ (PASS | FAIL)
- issues[] ✓ (problemas detectados)
- reviewed_task_ids[] ✓ (auditoría)
- reviewed_at ✓ (metadata)
- reviewer_id ✓ (metadata)

**Campos ELIMINADOS:**
- ~~is_coherent~~ (reemplazado por status)
- ~~incoherence_notes~~ (reemplazado por issues)
- ~~recommendation~~ (NO - esto no está en reviewer)
- ~~recommendation_reason~~ (NO)
- ~~conflicting_signals~~ (NO)
- ~~approval, authorization~~ (NO)

**Resultado:** ✅ PASS - Solo evaluación, NO autorización

---

### ValidatedDecision
**Campos definidos:**
- decision_id ✓ (UUID)
- task_id ✓ (ref)
- analysis_id ✓ (ref)
- review_id ✓ (ref)
- schema_valid ✓ (bool)
- references_valid ✓ (bool)
- review_passed ✓ (bool)
- guardrails_valid ✓ (bool)
- draft_allowed ✓ (bool - ÚNICA AUTORIZACIÓN)
- rejection_reasons[] ✓ (por qué draft_allowed=false)
- validated_at ✓ (metadata)

**Fórmula:**
```
draft_allowed = schema_valid AND references_valid AND review_passed AND guardrails_valid
```

**Campos ELIMINADOS:**
- ~~verified_facts~~ (no necesario, TaskCanonical ya valida)
- ~~tagged_inferences~~ (no necesario, ValidatedDecision es binario)
- ~~confidence tags~~ (simplificado a 4 booleanos)
- ~~conflicts_with_rules~~ (parte de guardrails_valid)
- ~~escalation_required~~ (implícito: draft_allowed=false)
- ~~uncertainty_level~~ (simplificado)

**Resultado:** ✅ PASS - Determinístico, fórmula clara, NO LLM

---

### HumanDecision
**Campos definidos:**
- decision_id ✓ (UUID)
- draft_id ✓ (ref a Gmail draft)
- decision ✓ (ACCEPT | REJECT | EDIT)
- reviewed_at ✓ (timestamp)
- reviewed_by ✓ (email para auditoría)

**Campos ELIMINADOS:**
- ~~justification~~ (no necesario, decisión es binaria)
- ~~modifications~~ (no aplicable, EDIT no modifica datos)
- ~~approval~~ (decision es el registro)
- ~~send_email~~ (NO - sistema nunca envía)

**Resultado:** ✅ PASS - Solo registro POST-draft

---

## ✅ Verificación 2: Sin Inferencia en TaskCanonical

**TaskCanonical derivados:**
- is_active = (status == "Pendiente") OR (status == "En progreso") → **Determinístico**
- is_blocked = (blocked_by IS NOT NULL) → **Determinístico**
- temporal_status = {overdue | due-soon | normal | no-deadline} → **Determinístico** (compara due_date vs hoy)
- days_to_due = ceil((due_date - today) / 86400) → **Determinístico** (cálculo matemático)
- validation_errors = lista de errores de validación → **Determinístico** (reglas aplicadas)

**Verificación:**
- [ ] No hay LLM en TaskCanonical
- [x] No hay llamadas a agentes
- [x] No hay "probabilidades"
- [x] Solo cálculos puros

**Resultado:** ✅ PASS - 100% determinístico

---

## ✅ Verificación 3: ReviewResult NO Autoriza Acciones

**ReviewResult fields:**
- `status` = PASS | FAIL → **Evaluación de coherencia**
- `issues[]` → **Detalles de problemas**
- NO tiene: recommendation, authorization, approval, escalation_required

**Lo que ocurre:**
1. Task Analyst genera TaskAnalysis (puede ser correcto o incorrecto)
2. Report Reviewer genera ReviewResult (evalúa coherencia)
3. Post-validator genera ValidatedDecision (toma decisión final)

**Verificación:**
- [x] ReviewResult NO tiene `recommendation` field
- [x] ReviewResult NO tiene `authorization` field
- [x] ReviewResult NO tiene `should_proceed` o equivalente
- [x] ValidatedDecision es quien decide (via draft_allowed)

**Resultado:** ✅ PASS - Reviewer solo evalúa

---

## ✅ Verificación 4: No Hay Envío Automático de Gmail

**Flujo actual:**
1. ValidatedDecision.draft_allowed = true
2. Gmail MCP **crea draft** (no envía)
3. Draft aparece en Gmail del usuario
4. Humano revisa draft
5. Humano decide qué hacer (enviar, rechazar, editar)
6. HumanDecision registra decisión
7. Sistema NO hace nada más

**Verificación:**
- [x] No hay campo `send_email` en ningún contrato
- [x] No hay `auto_send = true` en ningún lado
- [x] Gmail MCP solo `create_draft`, nunca `send_message`
- [x] HumanDecision es registro, no trigger

**Resultado:** ✅ PASS - Cero automatización de envíos

---

## ✅ Verificación 5: Sin Chain-of-Thought

**TaskAnalysis:**
- `summary` ✓ (resumen en lenguaje natural)
- `risks[]` ✓ (lista de riesgos)
- `recommendations[]` ✓ (acciones)
- NO `reasoning` ✗ (eliminado "traza completa de pensamiento")
- NO `evidence` ✗
- NO `chain_of_thought` ✗

**Verificación:**
- [x] No hay campo "reasoning"
- [x] No hay campo "chain_of_thought"
- [x] No hay "evidence" o "supporting points"
- [x] Solo: summary, risks, recommendations

**Resultado:** ✅ PASS - Sin metadatos de razonamiento

---

## ✅ Verificación 6: Seis Contratos, Seis Fronteras Coherentes

| # | Contrato | Frontera | Productor → Consumidor | Validación |
|---|----------|----------|------------------------|-----------|
| 1 | TaskFact | Notion → Core | Notion MCP → Deterministic Core | Fields, enums, types |
| 2 | TaskCanonical | Core → Agent | Deterministic Core → Task Analyst | Pure determinism |
| 3 | TaskAnalysis | Agent → Reviewer | Task Analyst → Report Reviewer | Schema, references |
| 4 | ReviewResult | Reviewer → Post-val | Report Reviewer → Post-validator | Status coherence |
| 5 | ValidatedDecision | Post-val → Gmail | Post-validator → Gmail MCP | Boolean logic (AND) |
| 6 | HumanDecision | Gmail → Audit | Human-in-the-Loop → Log | Decision ∈ {A,R,E} |

**Verificación:**
- [x] Cada frontera tiene productor y consumidor claros
- [x] No hay ciclos (1→2→3→4→5→6)
- [x] No hay "saltos" (ej: TaskFact directo a ReviewResult)
- [x] Cada contrato valida entrada de previo

**Resultado:** ✅ PASS - Arquitectura coherente

---

## ✅ Verificación 7: ValidatedDecision es ÚNICA Autorización

**Contratos que NO autorizan:**
- TaskFact → solo datos
- TaskCanonical → solo enriquecimiento
- TaskAnalysis → solo inferencia (risks, recommendations)
- ReviewResult → solo evaluación (PASS|FAIL)
- HumanDecision → solo registro (ACCEPT|REJECT|EDIT)

**ValidatedDecision:**
```
draft_allowed = schema_valid AND references_valid AND review_passed AND guardrails_valid
```

**Verificación:**
- [x] Solo `draft_allowed` puede ser true
- [x] Es fórmula determinista pura (sin LLM)
- [x] Todos los operandos son booleanos determinísticos
- [x] No hay "recomendación" que override esto

**Resultado:** ✅ PASS - Única autorización clara

---

## ✅ Verificación 8: HumanDecision es POST-Draft

**Flujo correcto:**
1. ValidatedDecision.draft_allowed = true
2. Gmail MCP creates draft
3. Draft exists in Gmail UI
4. Human reviews draft
5. Human creates HumanDecision (ACCEPT|REJECT|EDIT)
6. Sistema no hace nada más

**Lo que NO ocurre:**
- ~~Human approves BEFORE draft creation~~
- ~~Draft creation requires human approval first~~
- ~~System awaits HumanDecision before creating draft~~

**Verificación:**
- [x] Draft creation happens WHEN draft_allowed=true (no human needed yet)
- [x] HumanDecision happens AFTER draft exists (post-review)
- [x] No `approval_required` field in ValidatedDecision
- [x] No pre-flight human gate

**Resultado:** ✅ PASS - Correcto flujo POST-draft

---

## Summary: Contract Consistency Check

| Criterio | Status | Evidencia |
|----------|--------|-----------|
| Sin campos hipotéticos | ✅ PASS | TaskFact ⊆ Notion reales; TaskCanonical ⊆ determinístico |
| Sin inferencia en TaskCanonical | ✅ PASS | Solo cálculos (is_active, days_to_due, etc.) |
| ReviewResult NO autoriza | ✅ PASS | Solo status+issues, no recommendation/approval |
| No auto-send Gmail | ✅ PASS | Gmail MCP solo draft creation, no send |
| Sin chain-of-thought | ✅ PASS | TaskAnalysis: summary+risks+recommendations, no reasoning |
| 6 contratos, 6 fronteras | ✅ PASS | Flujo lineal 1→2→3→4→5→6, sin ciclos |
| ValidatedDecision única autorización | ✅ PASS | draft_allowed = boolean AND AND AND AND |
| HumanDecision POST-draft | ✅ PASS | Draft created BEFORE human review |

---

## CONTRACT GATE: ✅ **PASS**

**Condiciones de aprobación satisfechas:**
1. ✅ Arquitectura v2 corregida: Human-in-the-loop workflow post-draft
2. ✅ TaskFact alineado exclusivamente con Notion real
3. ✅ TaskCanonical solo determinístico
4. ✅ TaskAnalysis solo inferencia (no chain-of-thought)
5. ✅ ReviewResult simplificado, no autoriza
6. ✅ ValidatedDecision única autorización (fórmula determinista)
7. ✅ HumanDecision registro post-draft
8. ✅ Cero campos hipotéticos
9. ✅ Cero auto-envíos Gmail
10. ✅ Seis fronteras coherentes

**Archivos actualizados:**
- docs/ARCHITECTURE.md ✓
- docs/CONTRACTS.md ✓
- docs/CONTRACTS_SUMMARY.md ✓

**Siguiente fase:** Implementación de Pydantic schemas (sin lógica LLM/MCP todavía)

---

**Aprobado por:** Consistency Checker  
**Fecha:** 2026-08-29  
**Versión:** CONTRACT GATE v2
