# AI TaskOps v1

**Status:** E2E Validated Educational Project  
**Last Updated:** 2026-08-29

---

## Objetivo

AI TaskOps es un sistema de análisis y validación de tareas diseñado para demostrar cómo construir pipelines de IA deterministas con verificación exhaustiva, separación clara entre componentes probabilísticos y determinísticos, y rigurosos contratos de datos.

## Problema que Resuelve

Los sistemas de IA tradicionales sufren de:

- **Falta de trazabilidad:** Sin forma de saber por qué una decisión fue tomada
- **Contaminación probabilística:** Salida no determinista infiltrada en componentes críticos
- **Pérdida de fidelidad:** Errores de cálculo (fechas, conteos, tasas) no detectados
- **Sin auditabilidad:** Imposible revisar o reproducir decisiones

**Solución v1 → v2:**
- Análisis probabilístico aislado en agentes dedicados
- Validación determinista post-orquestación en `post_validator`
- Contratos de datos inmutables (Pydantic v2) en `src/domain/`
- Guardrails de integridad referencial y acciones contradictorias

---

## Arquitectura

### Flujo End-to-End

```
Notion Database (source of truth)
    ↓
Notion Adapter (read-only contract validation)
    ↓
TaskCanonical[] (immutable facts)
    ↓
BatchSummary (deterministic counts & status)
    ↓
Orchestrator (coordinates agents)
    ├─→ Analyst Agent (LLM: risk assessment + recommendations)
    │   └─→ TaskAnalysis (probabilistic output)
    │
    ├─→ Reviewer Agent (LLM: coherence validation)
    │   └─→ ReviewResult (probabilistic output)
    │
    └─→ Post-Validator v2 (deterministic checks)
        ├─ Schema validation
        ├─ Reference integrity (analysis_id, task_ids)
        ├─ Review status validation (COHERENT, PASS, FAIL)
        ├─ Guardrails (duplicates, contradictory actions, completed tasks)
        └─→ ValidatedDecision (draft_allowed flag)
             ↓
         Report Builder
             ↓
         Gmail Draft (output sink, create-only)
```

### Componentes Clave

#### Determinista (src/validation/)
- **post_validator.py:** Valida TaskAnalysis + ReviewResult contra TaskCanonical[]
  - Análisis vs. review ID consistency
  - Referencias a tareas existentes
  - Estado de revisión (COHERENT, PASS, FAIL)
  - Guardrails: duplicados, acciones contradictorias, tareas completadas

#### Probabilística (src/orchestration/)
- **Analyst Agent:** Evaluación de riesgos y recomendaciones
- **Reviewer Agent:** Validación de coherencia

#### Contratos (src/domain/)
- **TaskCanonical:** Hecho inmutable de Notion
- **BatchSummary:** Conteos y status determinísticos
- **TaskAnalysis:** Salida del Analyst (congelada, extra="forbid")
- **ReviewResult:** Salida del Reviewer (congelada, extra="forbid")
- **ValidatedDecision:** Decisión final post-validación

#### Adaptadores (src/adapters/)
- **notion/adapter.py:** Lee TaskCanonical desde Notion
- **report_builder.py:** Construye reportes para salida

---

## Separación Determinista vs Probabilística

| Componente | Tipo | Responsabilidad | Garantías |
|-----------|------|-----------------|-----------|
| Notion Adapter | Det | Lee hechos | Validación Pydantic |
| TaskCanonical | Det | Contrato de hecho | Inmutable (frozen=True) |
| BatchSummary | Det | Conteos y status | Coincide con source |
| Analyst Agent | Prob | Análisis + riesgos | Sin garantías formales |
| Reviewer Agent | Prob | Coherencia | Sin garantías formales |
| Post-Validator v2 | Det | Integridad referencial | 195/195 tests |
| Report Builder | Det | Construcción de salida | Determinista |

**Principio:** Aislar salida de LLM, validar exhaustivamente, solo permitir draft si todo es válido.

---

## Agentes

### Analyst Agent
- **Entrada:** TaskCanonical[] + BatchSummary
- **Salida:** TaskAnalysis (frozen, extra="forbid")
  - risk_findings: List[RiskFinding] (OVERDUE, DUE_TODAY, BLOCKED, etc.)
  - recommendations: List[Recommendation] (aciones sugeridas)
  - reasoning: str (sin cálculos numéricos ni porcentajes)

### Reviewer Agent
- **Entrada:** TaskAnalysis
- **Salida:** ReviewResult (frozen, extra="forbid")
  - status: ReviewStatus (COHERENT, PASS, INCOHERENT, FAIL)
  - coherence_check: CoherenceCheck (detalles de validación)
  - reviewed_task_ids: List[str]
  - limitations: str (no reclama determinismo)

---

## MCP Integrations

### Notion (read-only)
- **MCP Server:** Notion connector
- **Capacidad:** `notion-fetch` para leer TaskCanonical
- **Restricción:** Solo lectura, validación de contrato

### Gmail (draft-only)
- **MCP Server:** Claude AI Gmail connector
- **Capacidades:** `create_draft` (crear), `get_draft` (recuperar)
- **Restricción:** NO send, NO forward, NO delete

---

## Guardrails / Security

### Validación de Integridad
1. **analysis_id consistency:** review.analysis_id == analysis.analysis_id
2. **Reference integrity:** Todo risk_id, recommendation_id, reviewed_id debe existir en TaskCanonical[]
3. **No acciones contradictorias:** Misma tarea no puede tener "approve" + "reject"
4. **Sin duplicados:** reviewed_task_ids, risk_ids, recommendation_ids
5. **Sin recomendaciones en completadas:** Recommendation.task_id ≠ completada

### Seguridad de Datos
- **Sin credenciales:** `.gitignore` excluye `.env`, `credentials.json`, `*.key`, `*.pem`
- **Notion read-only:** Las credenciales de Notion no están en el repo
- **Gmail draft-only:** El token de Gmail solo puede crear/recuperar borradores

---

## Factual Fidelity: v1 → v2

### Errores Detectados en v1
1. **Errores de fechas:** Zona horaria inconsistente
2. **Conteos incorrectos:** active_tasks + completed_tasks ≠ total_tasks
3. **Completion rate:** Cálculos manuales con errores de redondeo
4. **Reviewer probabilístico:** Status sin validación de contrato

### Correcciones en v2
1. **BatchSummary:** Determinista, calcula localmente desde source
2. **RiskFinding:** Enums estrictos (OVERDUE, DUE_TODAY, etc.)
3. **Post-Validator v2:**
   - Valida analysis_id consistency
   - Verifica referencias exhaustivamente
   - Detecta acciones contradictorias
   - Acumula TODOS los rechazos (sin early exit)
4. **ReviewStatus enum:** Valor fijo, validado en contrato

---

## Testing

### Suite
- **Total tests:** 195
- **Status:** 195 PASS, 0 FAIL, 0 ERROR
- **Coverage areas:**
  - `test_schemas.py`: Contratos Pydantic (immutability, extra="forbid", validators)
  - `test_batch_summary_invariants.py`: BatchSummary vs source
  - `test_post_validation.py`: Post-Validator v2 (referencias, guardrails, múltiples fallos)
  - `test_task_analyst_evals.py`: Analyst Agent outputs
  - `test_reviewer_evals.py`: Reviewer Agent outputs

### Ejecución
```bash
python -m pytest
# Result: 195 passed, 5 warnings in 0.32s
```

---

## Code Quality

### Lint (Ruff)
```bash
ruff check .
# Result: All checks passed!
```

**Reglas aplicadas:**
- SIM102: Simplificación de if anidados
- B904: Exception chaining (raise ... from exc)
- BLE001: Excepciones específicas (no bare Exception)
- Python 3.9 compatible (`from __future__ import annotations`)

### Format (Ruff)
```bash
ruff format --check .
# Result: 49 files already formatted
```

### Type Checking (Pyright)
```bash
pyright
# Result: 0 errors, 0 warnings, 0 informations
```

### Python Version
- **Baseline:** Python 3.9+
- **Verificado en CI:** Python 3.9.7

---

## CI/CD

### GitHub Actions
- **Workflow:** `.github/workflows/ci.yml`
- **Triggers:** push (main, develop), pull_request
- **Steps:**
  1. Checkout
  2. Setup Python 3.9 + cache pip
  3. Install dev dependencies
  4. Ruff lint
  5. Ruff format check
  6. Pyright
  7. Pytest

**Acciones pinned:** v4 (actions/checkout, actions/setup-python)

---

## Instalación

### Requisitos
- Python 3.9+
- pip

### Desarrollo (con tests, lint, type checking)
```bash
python -m pip install -e ".[dev]"
```

### Producción (solo runtime)
```bash
python -m pip install .
```

### Dependencias
**Runtime:**
- pydantic >= 2.13

**Dev:**
- pytest >= 8.4
- pytest-cov >= 4.1
- ruff >= 0.1.0
- pyright >= 1.1.300

---

## Ejecución Local

### Verificación de Calidad
```bash
# Lint
ruff check .

# Format check
ruff format --check .

# Type checking
pyright

# Tests
python -m pytest

# All together
ruff check . && ruff format --check . && pyright && python -m pytest
```

### Flujo End-to-End (si MCP está configurado)
```python
# Requiere credenciales de Notion + Gmail configuradas
from src.orchestration.orchestrator import orchestrate_validation

decision = await orchestrate_validation(
    canonical_tasks=tasks, batch_summary=summary, validated_at=datetime.now(timezone.utc)
)
```

---

## Estructura del Repositorio

```
.
├── README.md                           # Este archivo
├── pyproject.toml                      # Dependencias, metadata
├── .github/
│   └── workflows/
│       └── ci.yml                      # GitHub Actions
├── .gitignore                          # Exclusiones de versionado
├── src/
│   ├── domain/                         # Contratos (Pydantic)
│   │   ├── __init__.py
│   │   ├── batch_summary.py            # BatchSummary (counts)
│   │   ├── task_analyst_contract.py    # TaskAnalysis, Recommendation
│   │   ├── reviewer_contract.py        # ReviewResult, ReviewStatus
│   │   ├── risk_contracts.py           # RiskFinding
│   │   ├── draft_contracts.py          # DraftArtifact
│   │   └── decision_contracts.py       # ValidatedDecision
│   ├── validation/
│   │   ├── __init__.py
│   │   └── post_validator.py           # Post-Validator v2
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── notion/
│   │   │   ├── __init__.py
│   │   │   └── adapter.py              # Notion read-only
│   │   └── report_builder.py           # Report construction
│   └── orchestration/
│       ├── __init__.py
│       └── orchestrator.py             # Orquesta agentes
├── tests/
│   ├── test_schemas.py                 # Validación de contratos
│   ├── test_batch_summary_invariants.py # BatchSummary
│   ├── test_post_validation.py         # Post-Validator v2
│   ├── test_task_analyst_evals.py      # Analyst outputs
│   ├── test_reviewer_evals.py          # Reviewer outputs
│   └── conftest.py                     # Fixtures pytest
└── docs/
    ├── ARCHITECTURE.md                 # Diseño detallado
    ├── CONTRACTS.md                    # Especificación de datos
    └── SECURITY.md                     # Decisiones de seguridad
```

---

## Limitaciones

1. **Notion read-only:** No crea ni modifica tareas en Notion
2. **Gmail draft-only:** No envía borradores automáticamente
3. **Agentes probabilísticos:** Sin garantías formales de exactitud
4. **Post-Validator solo referencial:** No valida semántica de recomendaciones
5. **No multi-tenant:** Acceso a un único espacio de trabajo Notion
6. **Cobertura de riesgos limitada:** OVERDUE, DUE_TODAY, BLOCKED, COMPLETION_GAP, INFERENCE
   - No detecta dependencias entre tareas
   - No analiza capacidad de recursos
   - No predice desviaciones de cronograma

---

## Lecciones Aprendidas

### Determinismo es Difícil
- LLMs son probabilísticos por diseño
- El aislamiento y validación post-orquestación son críticos
- Contratos de datos (Pydantic v2) previenen degradación silenciosa

### Contratos Congelados Funcionan
- `frozen=True + extra="forbid"` detecta cambios de esquema
- Mejor tener explosión temprana que datos corruptos silenciosos
- Las migraciones de schema requieren versiones explícitas

### Validación Exhaustiva es No Negociable
- 195 tests dan confianza
- Cada punto de referencia debe validarse
- Guardrails previenen downstream issues (report builder, redactor)

### MCP Constraints son Protecciones
- read-only en Notion = no datos corruptos en source
- draft-only en Gmail = no correos accidentales
- Las restricciones deben ser verificables en el código

---

## Referencias

- [Pydantic v2 Migration Guide](https://docs.pydantic.dev/latest/concepts/migration/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [Ruff Linter](https://github.com/astral-sh/ruff)
- [Pyright Type Checker](https://github.com/microsoft/pyright)

---

**Proyecto educativo. No está en producción. Para uso en investigación y desarrollo.**
