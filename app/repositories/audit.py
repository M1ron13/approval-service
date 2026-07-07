from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def record(
        self,
        *,
        workspace_id: str,
        request_id: uuid.UUID,
        actor_user_id: str,
        action: str,
        from_status: str | None,
        to_status: str,
    ) -> AuditLog:
        row = AuditLog(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            request_id=request_id,
            actor_user_id=actor_user_id,
            action=action,
            from_status=from_status,
            to_status=to_status,
        )
        self.session.add(row)
        return row
