"""Notion read-only adapter: Raw records → TaskFact[]."""

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from src.domain import TaskFact, TaskPriority, TaskStatus


def notion_to_task_facts(
    notion_records: list[dict[str, Any]],
    retrieved_at: datetime,
    stop_on_error: bool = True,
) -> tuple[list[TaskFact], list[str]]:
    """
    Translate raw Notion records to TaskFact[].

    Args:
        notion_records: Raw Notion API records (or fixtures)
        retrieved_at: Explicit timestamp (UTC) for retrieval
        stop_on_error: If True, return on first error; if False, collect all

    Returns:
        (task_facts, errors) where errors is empty if all valid

    Guarantees:
        - All-or-nothing: if any record invalid, batch fails
        - No filtering (Completada included)
        - No inference (missing values → error)
        - Strict enum validation
    """
    task_facts = []
    errors = []

    for i, record in enumerate(notion_records):
        try:
            fact = _validate_and_convert_record(record, retrieved_at, i)
            task_facts.append(fact)
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            error_msg = f"Record {i}: {e!s}"
            errors.append(error_msg)
            if stop_on_error:
                return [], errors

    if errors:
        return [], errors

    return task_facts, []


def _validate_and_convert_record(
    record: dict[str, Any],
    retrieved_at: datetime,
    index: int,
) -> TaskFact:
    """
    Validate single Notion record and convert to TaskFact.

    Raises ValueError if any field invalid.
    """
    # Extract fields
    title = record.get("title", "").strip()
    status_str = record.get("status", "").strip()
    priority_str = record.get("priority", "").strip()
    due_date_str = record.get("due_date")
    blocked_by = record.get("blocked_by")
    notion_id = record.get("id", "").strip()
    source_url = record.get("source_url", "").strip()

    # Validate title
    if not title:
        raise ValueError("Missing or empty title")

    # Validate status (strict enum)
    try:
        status = TaskStatus(status_str)
    except ValueError as exc:
        raise ValueError(f"Invalid status '{status_str}': must be one of {[s.value for s in TaskStatus]}") from exc

    # Validate priority (strict enum)
    try:
        priority = TaskPriority(priority_str)
    except ValueError as exc:
        raise ValueError(
            f"Invalid priority '{priority_str}': must be one of {[p.value for p in TaskPriority]}"
        ) from exc

    # Validate due_date (ISO8601 or null)
    due_date = None
    if due_date_str:
        try:
            # Convert Z to +00:00 for Python 3.9 compatibility
            normalized_date_str = due_date_str.replace("Z", "+00:00") if due_date_str.endswith("Z") else due_date_str
            due_date = datetime.fromisoformat(normalized_date_str)
            if due_date.tzinfo is None:
                due_date = due_date.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid due_date '{due_date_str}': must be ISO8601 or null") from exc

    # blocked_by is TEXT, preserve literally (never interpret as reference)
    if blocked_by is None:
        blocked_by = None
    else:
        blocked_by = str(blocked_by).strip() if blocked_by else None

    # Validate notion_id (must exist)
    if not notion_id:
        raise ValueError("Missing or empty id")

    # Validate source_url (must be valid URL)
    if not source_url:
        raise ValueError("Missing or empty source_url")
    try:
        result = urlparse(source_url)
        if not all([result.scheme, result.netloc]):
            raise ValueError(f"Invalid URL format: '{source_url}'")
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"Invalid source_url: {exc!s}") from exc

    # Construct TaskFact (no filtering, no inference)
    return TaskFact(
        id=notion_id,
        title=title,
        status=status,
        priority=priority,
        due_date=due_date,
        blocked_by=blocked_by,
        source_url=source_url,
        retrieved_at=retrieved_at,
    )
