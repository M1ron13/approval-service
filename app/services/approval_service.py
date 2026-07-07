from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import Principal
from app.domain.enums import Action, EventType, RequestStatus
from app.domain.state_machine import (
    action_for,
    assert_transition,
    event_for,
)
from app.errors import Conflict, NotFound
from app.middleware import idempotency as idem
from app.middleware.idempotency import IdempotencyContext
from app.models import ApprovalRequest
from app.models._types import utcnow
from app.repositories import (
    ApprovalRepository,
    AuditRepository,
    IdempotencyRepository,
    OutboxRepository,
)
from app.schemas import CreateApprovalRequest
from app.services.mappers import response_body

# Result of a mutating operation: HTTP status + JSON body (camelCase whitelist).
MutationResult = tuple[int, dict[str, Any]]


class ApprovalService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.requests = ApprovalRepository(session)
        self.audit = AuditRepository(session)
        self.outbox = OutboxRepository(session)
        self.idempotency = IdempotencyRepository(session)

    # ---- reads -------------------------------------------------------------

    async def get(self, *, workspace_id: str, request_id: uuid.UUID) -> ApprovalRequest:
        request = await self.requests.get(
            workspace_id=workspace_id, request_id=request_id
        )
        if request is None:
            # Never leak existence across workspaces: 404, not 403.
            raise NotFound("Approval request not found")
        return request

    async def list(
        self,
        *,
        workspace_id: str,
        status: RequestStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalRequest], int]:
        return await self.requests.list(
            workspace_id=workspace_id, status=status, limit=limit, offset=offset
        )

    # ---- outbox payload (redacted, safe fields only) -----------------------

    @staticmethod
    def _outbox_payload(
        request: ApprovalRequest, *, actor_user_id: str, event_type: EventType
    ) -> dict[str, Any]:
        return {
            "workspace_id": request.workspace_id,
            "request_id": str(request.id),
            "source_type": request.source_type.value,
            "source_id": request.source_id,
            "status": request.status.value,
            "actor_user_id": actor_user_id,
            "event_type": event_type.value,
            "occurred_at": utcnow().isoformat(),
        }

    # ---- mutations ---------------------------------------------------------

    async def create(
        self,
        *,
        principal: Principal,
        body: CreateApprovalRequest,
        ctx: IdempotencyContext,
    ) -> MutationResult:
        replay = await self._replay(principal.workspace_id, ctx)
        if replay is not None:
            return replay

        request = self.requests.create(
            workspace_id=principal.workspace_id,
            source_type=body.source_type,
            source_id=body.source_id,
            title=body.title,
            description=body.description,
            created_by=principal.user_id,
            reviewer_user_ids=body.reviewer_user_ids,
        )
        await self.session.flush()

        self.audit.record(
            workspace_id=principal.workspace_id,
            request_id=request.id,
            actor_user_id=principal.user_id,
            action=Action.created.value,
            from_status=None,
            to_status=RequestStatus.pending.value,
        )
        self.outbox.add(
            workspace_id=principal.workspace_id,
            aggregate_id=request.id,
            event_type=EventType.created.value,
            payload=self._outbox_payload(
                request, actor_user_id=principal.user_id, event_type=EventType.created
            ),
        )
        body_dict = response_body(request)
        return await self._commit(principal.workspace_id, ctx, 201, body_dict)

    async def decide(
        self,
        *,
        principal: Principal,
        request_id: uuid.UUID,
        target: RequestStatus,
        note: str | None,
        ctx: IdempotencyContext | None,
    ) -> MutationResult:
        if ctx is not None:
            replay = await self._replay(principal.workspace_id, ctx)
            if replay is not None:
                return replay

        request = await self.requests.get(
            workspace_id=principal.workspace_id, request_id=request_id
        )
        if request is None:
            raise NotFound("Approval request not found")

        from app.domain.state_machine import IllegalTransition

        current = request.status
        try:
            assert_transition(current, target)
        except IllegalTransition as exc:
            raise Conflict(str(exc), {"from": current.value, "to": target.value}) from exc

        request.status = target
        request.resolved_by = principal.user_id
        request.resolved_at = utcnow()
        request.resolution_note = note

        event_type = event_for(target)
        self.audit.record(
            workspace_id=principal.workspace_id,
            request_id=request.id,
            actor_user_id=principal.user_id,
            action=action_for(target).value,
            from_status=current.value,
            to_status=target.value,
        )
        self.outbox.add(
            workspace_id=principal.workspace_id,
            aggregate_id=request.id,
            event_type=event_type.value,
            payload=self._outbox_payload(
                request, actor_user_id=principal.user_id, event_type=event_type
            ),
        )
        await self.session.flush()
        body_dict = response_body(request)
        return await self._commit(principal.workspace_id, ctx, 200, body_dict)

    # ---- idempotency plumbing ---------------------------------------------

    async def _replay(
        self, workspace_id: str, ctx: IdempotencyContext
    ) -> MutationResult | None:
        stored = await idem.find_replay(
            self.idempotency, workspace_id=workspace_id, ctx=ctx
        )
        if stored is None:
            return None
        return stored.response_status, dict(stored.response_body)

    async def _commit(
        self,
        workspace_id: str,
        ctx: IdempotencyContext | None,
        status: int,
        body_dict: dict[str, Any],
    ) -> MutationResult:
        if ctx is not None:
            idem.persist(
                self.idempotency,
                workspace_id=workspace_id,
                ctx=ctx,
                response_status=status,
                response_body=body_dict,
            )
        try:
            await self.session.commit()
        except IntegrityError:
            # Concurrent request with the same idempotency key won the race.
            await self.session.rollback()
            if ctx is not None:
                stored = await idem.find_replay(
                    self.idempotency, workspace_id=workspace_id, ctx=ctx
                )
                if stored is not None:
                    return stored.response_status, dict(stored.response_body)
            raise
        return status, body_dict
