# Arquitectura: AI TaskOps v1

## Overview

AI TaskOps es un sistema de análisis de tareas basado en agentes de IA con validación determinista post-orquestación.

## Capas

### 1. Data Ingestion (Notion)
- read-only adapter
- TaskCanonical[] validation
- frozen=True, extra="forbid"

### 2. Orchestration
- Analyst Agent (risk assessment)
- Reviewer Agent (coherence validation)
- Retorna ambos para validación

### 3. Validation (Post-Validator v2)
- Schema validation
- Reference integrity (analysis_id, task_ids)
- Review status validation
- Guardrails (duplicados, contradictiones, completed tasks)
- Draft decision (ALL checks pass)

### 4. Report Building
- Determinista
- Construye narrativa
- No inventa datos

### 5. Output (Gmail)
- draft-only MCP
- User reviews antes de enviar
- Sin automatización

---

**AI TaskOps v1 (2026-08-29)**
