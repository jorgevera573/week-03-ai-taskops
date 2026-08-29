"""External integrations layer."""

from .notion.adapter import notion_to_task_facts

__all__ = ["notion_to_task_facts"]
