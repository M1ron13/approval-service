from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import Principal, require
from app.db import get_session
from app.domain.enums import RequestStatus, Scope
from app.middleware import idempotency as idem
from app.schemas import (
    ApprovalRequestResponse,
    ApproveBody,
    CancelBody,
    CreateApprovalRequest,
    ListResponse,
    RejectBody,
)
from app.services import ApprovalService
from app.services.mappers import to_response

router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/approval-requests",
    tags=["approval-requests"],
)


@router.post("", status_code=201, response_model=ApprovalRequestResponse)
async def create_request(
    workspace_id: str,
    request: Request,
    body: CreateApprovalRequest,
    principal: Principal = Depends(require(Scope.create)),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    ctx = await idem.build_context(request, required=True)
    assert ctx is not None  # required=True guarantees non-None
    service = ApprovalService(session)
    status, payload = await service.create(principal=principal, body=body, ctx=ctx)
    return JSONResponse(status_code=status, content=payload)


@router.get("", response_model=ListResponse)
async def list_requests(
    workspace_id: str,
    status: RequestStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    principal: Principal = Depends(require(Scope.read)),
    session: AsyncSession = Depends(get_session),
) -> ListResponse:
    service = ApprovalService(session)
    items, total = await service.list(
        workspace_id=principal.workspace_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return ListResponse(items=[to_response(i) for i in items], total=total)


@router.get("/{request_id}", response_model=ApprovalRequestResponse)
async def get_request(
    workspace_id: str,
    request_id: uuid.UUID,
    principal: Principal = Depends(require(Scope.read)),
    session: AsyncSession = Depends(get_session),
) -> ApprovalRequestResponse:
    service = ApprovalService(session)
    request = await service.get(
        workspace_id=principal.workspace_id, request_id=request_id
    )
    return to_response(request)


async def _decide(
    request: Request,
    session: AsyncSession,
    principal: Principal,
    request_id: uuid.UUID,
    target: RequestStatus,
    note: str | None,
) -> JSONResponse:
    ctx = await idem.build_context(request, required=False)
    service = ApprovalService(session)
    status, payload = await service.decide(
        principal=principal,
        request_id=request_id,
        target=target,
        note=note,
        ctx=ctx,
    )
    return JSONResponse(status_code=status, content=payload)


@router.post("/{request_id}/approve", response_model=ApprovalRequestResponse)
async def approve_request(
    workspace_id: str,
    request_id: uuid.UUID,
    request: Request,
    body: ApproveBody | None = None,
    principal: Principal = Depends(require(Scope.decide)),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    note = body.comment if body else None
    return await _decide(
        request, session, principal, request_id, RequestStatus.approved, note
    )


@router.post("/{request_id}/reject", response_model=ApprovalRequestResponse)
async def reject_request(
    workspace_id: str,
    request_id: uuid.UUID,
    request: Request,
    body: RejectBody,
    principal: Principal = Depends(require(Scope.decide)),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return await _decide(
        request, session, principal, request_id, RequestStatus.rejected, body.reason
    )


@router.post("/{request_id}/cancel", response_model=ApprovalRequestResponse)
async def cancel_request(
    workspace_id: str,
    request_id: uuid.UUID,
    request: Request,
    body: CancelBody,
    principal: Principal = Depends(require(Scope.cancel)),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    return await _decide(
        request, session, principal, request_id, RequestStatus.cancelled, body.reason
    )
