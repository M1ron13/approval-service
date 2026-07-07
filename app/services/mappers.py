from __future__ import annotations

from typing import Any

from app.models import ApprovalRequest
from app.schemas import ApprovalRequestResponse


def to_response(request: ApprovalRequest) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=request.id,
        workspace_id=request.workspace_id,
        source_type=request.source_type,
        source_id=request.source_id,
        title=request.title,
        description=request.description,
        status=request.status,
        created_by=request.created_by,
        resolved_by=request.resolved_by,
        resolved_at=request.resolved_at,
        resolution_note=request.resolution_note,
        reviewer_user_ids=sorted(r.user_id for r in request.reviewers),
        created_at=request.created_at,
        updated_at=request.updated_at,
    )


def response_body(request: ApprovalRequest) -> dict[str, Any]:
    """JSON-serialisable, camelCase whitelist body for a request."""
    return to_response(request).model_dump(by_alias=True, mode="json")
