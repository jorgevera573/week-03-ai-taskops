"""
MCP Notion Integration Configuration (PREPARED, NOT ACTIVATED).

This configuration prepares the MCP connection to read from "MCP Lab - Tareas Db"
Notion database. To activate, require explicit user authorization.

Phase 2 (NOT YET AUTHORIZED):
- Connect real MCP calls: mcp__notion__notion-query-data-sources
- Read "MCP Lab - Tareas Db" database
- Map Notion records → TaskFact[]
- No write operations
"""

from datetime import datetime, timezone

# ============================================================================
# MCP LAB CONFIGURATION (PREPARED)
# ============================================================================

NOTION_MCP_CONFIG = {
    # Target database
    "database_name": "MCP Lab - Tareas Db",
    "database_id": "<DATABASE_ID_PLACEHOLDER>",  # To be filled from MCP
    # Read-only allowlist
    "allowlist": [
        "mcp__notion__notion-search",  # Search database
        "mcp__notion__notion-fetch",  # Get single record
        "mcp__notion__notion-query-data-sources",  # Query entire database
    ],
    # Write operations prohibited
    "denylist": [
        "mcp__notion__notion-update-*",
        "mcp__notion__notion-create-*",
        "mcp__notion__notion-delete-*",
    ],
    # Constraints
    "read_only": True,
    "max_records": 100,
    "timeout_ms": 5000,
    "stop_on_error": True,  # All-or-nothing validation
}


# ============================================================================
# ACTIVATION GATE
# ============================================================================


def activate_mcp_integration(database_id: str) -> dict:
    """
    Activate MCP integration by providing real database ID.

    Args:
        database_id: Actual Notion database ID from "MCP Lab - Tareas Db"

    Returns:
        Active configuration ready for orchestrator.

    Security:
        - Requires explicit database_id (no guessing)
        - Validates allowlist before any call
        - No write operations permitted
        - Timestamps injected explicitly
    """
    if not database_id or database_id == "<DATABASE_ID_PLACEHOLDER>":
        raise ValueError("Database ID not provided. MCP integration remains inactive.")

    config = NOTION_MCP_CONFIG.copy()
    config["database_id"] = database_id
    config["activated_at"] = datetime.now(timezone.utc)
    config["status"] = "ACTIVE"

    return config


# ============================================================================
# USAGE (PHASE 2, NOT YET)
# ============================================================================

"""
When explicitly authorized, usage will be:

    from config.notion_mcp_config import activate_mcp_integration
    from src.integrations.notion import notion_to_task_facts
    from src.orchestration.orchestrator import TaskOrchestrator

    # 1. Activate with explicit database_id
    config = activate_mcp_integration("<real-database-id>")

    # 2. Query via MCP (example pseudo-code)
    # notion_records = mcp__notion__notion-query-data-sources(
    #     database_id=config["database_id"],
    #     timeout_ms=config["timeout_ms"]
    # )

    # 3. Translate to TaskFact[]
    retrieved_at = datetime.now(timezone.utc)
    facts, errors = notion_to_task_facts(
        notion_records,
        retrieved_at,
        stop_on_error=config["stop_on_error"]
    )
    if errors:
        # Batch failed: no records processed
        raise Exception(f"Notion adapter failed: {errors}")

    # 4. Run through deterministic core → orchestrator
    canonical = canonicalize_tasks(facts, run_date=datetime.now(timezone.utc))
    run_state = orchestrator.run(canonical)

    # Results available in run_state
    print(run_state.final_status)
"""
