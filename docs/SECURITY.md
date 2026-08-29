# Security: AI TaskOps v1

## MCP Constraints

### Notion (read-only)
- Credential: Not in repository
- Capability: notion-fetch only
- Operation: TaskCanonical read
- Guarantee: Source integrity maintained

### Gmail (draft-only)
- Credential: Not in repository
- Capabilities: create_draft, get_draft
- Operations: Borradores, sin envío automático
- Guarantee: User reviews before sending

## Data Protection

### No Credentials in Repo
- .gitignore excludes: .env, credentials.json, *.key, *.pem
- Verified: No secrets detected in source

### Input Validation
- All Pydantic models: extra="forbid"
- Task IDs validated against source
- Enum values strictly typed
- No SQL injection (Pydantic parsing)
- No code injection (frozen models)

### Exception Handling
- Specific exception types (B904/BLE001)
- Exception chaining (raise ... from exc)
- No bare Exception catches
- Python 3.9 compatible

## Audit Trail

### Deterministic Decision Path
1. TaskCanonical[] loaded from Notion
2. Analyst produces TaskAnalysis
3. Reviewer produces ReviewResult
4. Post-Validator checks accumulate
5. ValidatedDecision returned with all reasons

### Traceability
- analysis_id: Links analysis to review
- rejection_reasons[]: All validation failures
- validated_at: Timestamp
- No silent failures

---

**AI TaskOps v1 (2026-08-29)**
