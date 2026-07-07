from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import RequestStatus, SourceType
from app.models import ApprovalRequest, ApprovalReviewer


class ApprovalRepository:
    """Data access for approval requests. Every method is scoped by workspace_id."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def create(
        self,
        *,
        workspace_id: str,
        source_type: SourceType,
        source_id: str,
        title: str,
        description: str | None,
        created_by: str,
        reviewer_user_ids: list[str],
    ) -> ApprovalRequest:
        request = ApprovalRequest(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            source_type=source_type,
            source_id=source_id,
            title=title,
            description=description,
            status=RequestStatus.pending,
            created_by=created_by,
        )
        request.reviewers = [
            ApprovalReviewer(user_id=uid) for uid in reviewer_user_ids
        ]
        self.session.add(request)
        return request

    async def get(
        self, *, workspace_id: str, request_id: uuid.UUID
    ) -> ApprovalRequest | None:
        stmt = select(ApprovalRequest).where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.workspace_id == workspace_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list(
        self,
        *,
        workspace_id: str,
        status: RequestStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ApprovalRequest], int]:
        base = select(ApprovalRequest).where(
            ApprovalRequest.workspace_id == workspace_id
        )
        if status is not None:
            base = base.where(ApprovalRequest.status == status)

        count_stmt = select(func.count()).select_from(base.subquery())
        total = (await self.session.execute(count_stmt)).scalar_one()

        page_stmt = (
            base.order_by(ApprovalRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await self.session.execute(page_stmt)).scalars().all())
        return items, int(total)
