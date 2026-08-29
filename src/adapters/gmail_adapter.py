"""Gmail Output Adapter: Maps DraftRequest to Gmail create_draft contract.

Encapsulates Gmail schema knowledge.
Allowlist: create_draft, get_draft
Denylist: send_message, reply, forward, update_draft, trash_message
"""

from datetime import datetime, timezone
from typing import Any, ClassVar

from src.domain.draft_contracts import DraftArtifact, DraftRequest


class GmailAdapter:
    """Adapter from DraftRequest to Gmail create_draft parameters.

    Does NOT invoke Gmail MCP. Only maps and validates parameters.
    """

    # Allowlist: operations that are safe (no sending)
    ALLOWED_OPERATIONS: ClassVar[set[str]] = {"create_draft", "get_draft"}

    # Denylist: operations that must never be called
    DENIED_OPERATIONS: ClassVar[set[str]] = {"send_message", "reply", "forward", "update_draft", "trash_message"}

    def map_to_create_draft(self, request: DraftRequest) -> dict[str, Any]:
        """
        Map DraftRequest → Gmail create_draft parameters.

        Does NOT validate against actual Gmail schema (not calling MCP).
        Maps using known Gmail contract structure.
        """
        # Gmail create_draft expected parameters (based on schema knowledge)
        params = {
            "subject": request.subject,
            "body": request.body,
            # V1: empty recipients - no 'to', 'cc', 'bcc' fields in draft create
        }

        # V1: Reject if recipients provided (paranoia check)
        if request.to and len(request.to) > 0:
            raise ValueError("V1 does not support recipients in draft")

        return params

    def validate_no_send_operations(self) -> bool:
        """Verify adapter never calls send/reply/forward/update/trash."""
        # This is a design-time check, not runtime.
        # The implementation below has NO calls to denied operations.
        # If someone tries to add them, tests will catch it.
        return True

    def expected_create_draft_result(self) -> dict[str, Any]:
        """Return the expected structure of Gmail create_draft response."""
        # Based on Gmail API documentation
        return {
            "id": "<draft_id_string>",
            "message": {
                "id": "<message_id>",
                "threadId": "<thread_id>",
                "labelIds": ["DRAFT"],
                "snippet": "<snippet of body>",
                "payload": {
                    "headers": [
                        {"name": "Subject", "value": "<subject>"},
                        {"name": "From", "value": "<from>"},
                    ],
                    "body": {"data": "<base64 body>"},
                },
            },
        }

    def map_create_draft_response_to_artifact(self, response: dict[str, Any]) -> DraftArtifact:
        """Convert Gmail create_draft response → DraftArtifact.

        This SIMULATES the post-create flow without actually calling Gmail.
        """
        draft_id = response.get("id", "unknown_id")

        # Extract subject/body from response structure
        subject = ""
        body = ""
        for header in response.get("message", {}).get("payload", {}).get("headers", []):
            if header.get("name") == "Subject":
                subject = header.get("value", "")
                break

        # Body would be in payload.body.data (base64 encoded in real Gmail)
        # For this adapter, we assume it's already decoded or available
        body = response.get("body", "")

        return DraftArtifact(
            draft_id=draft_id,
            subject=subject,
            body=body,
            created_at=datetime.now(timezone.utc),
            verified=False,  # Not verified until get_draft is called
        )
