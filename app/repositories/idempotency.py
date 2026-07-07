from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IdempotencyKey


class IdempotencyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(
        self, *, workspace_id: str, key: str, method: str, path: str
    ) -> IdempotencyKey | None:
        stmt = select(IdempotencyKey).where(
            IdempotencyKey.workspace_id == workspace_id,
            IdempotencyKey.idempotency_key == key,
            IdempotencyKey.method == method,
            IdempotencyKey.path == path,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    def add(
        self,
        *,
        workspace_id: str,
        key: str,
        method: str,
        path: str,
        request_hash: str,
        response_status: int,
        response_body: dict[str, Any],
    ) -> IdempotencyKey:
        row = IdempotencyKey(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            idempotency_key=key,
            method=method,
            path=path,
            request_hash=request_hash,
            response_status=response_status,
            response_body=response_body,
        )
        self.session.add(row)
        return row
