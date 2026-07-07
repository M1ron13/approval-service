from __future__ import annotations

import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.models import AuditLog, OutboxEvent
from app.services import OutboxDispatcher
from tests.conftest import auth_headers, base_url, create_payload, new_key

ALLOWED_PAYLOAD_KEYS = {
    "workspace_id",
    "request_id",
    "source_type",
    "source_id",
    "status",
    "actor_user_id",
    "event_type",
    "occurred_at",
}


async def test_create_then_approve_writes_two_audit_rows(client: AsyncClient) -> None:
    ws = "ws_a"
    created = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    rid = created.json()["id"]
    await client.post(
        f"{base_url(ws)}/{rid}/approve",
        json={"comment": "ok"},
        headers=auth_headers(workspace=ws),
    )

    maker = client._sessionmaker  # type: ignore[attr-defined]
    async with maker() as session:
        rows = list(
            (
                await session.execute(
                    select(AuditLog)
                    .where(AuditLog.request_id == uuid.UUID(rid))
                    .order_by(AuditLog.created_at)
                )
            )
            .scalars()
            .all()
        )
    assert len(rows) == 2
    assert rows[0].action == "created"
    assert rows[0].from_status is None
    assert rows[0].to_status == "pending"
    assert rows[1].action == "approved"
    assert rows[1].from_status == "pending"
    assert rows[1].to_status == "approved"


async def test_outbox_row_per_mutation_with_redacted_payload(
    client: AsyncClient,
) -> None:
    ws = "ws_a"
    created = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    rid = created.json()["id"]
    await client.post(
        f"{base_url(ws)}/{rid}/reject",
        json={"reason": "Brand tone is wrong"},
        headers=auth_headers(workspace=ws),
    )

    maker = client._sessionmaker  # type: ignore[attr-defined]
    async with maker() as session:
        events = list(
            (
                await session.execute(
                    select(OutboxEvent)
                    .where(OutboxEvent.aggregate_id == uuid.UUID(rid))
                    .order_by(OutboxEvent.created_at)
                )
            )
            .scalars()
            .all()
        )

    assert [e.event_type for e in events] == [
        "approval_request.created",
        "approval_request.rejected",
    ]
    for e in events:
        assert set(e.payload.keys()) == ALLOWED_PAYLOAD_KEYS
        # free-text fields must never be in the outbox payload
        assert "title" not in e.payload
        assert "description" not in e.payload
        # and the reject reason must not leak
        assert "Brand tone is wrong" not in str(e.payload)


async def test_dispatcher_marks_published(client: AsyncClient) -> None:
    ws = "ws_a"
    await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    maker = client._sessionmaker  # type: ignore[attr-defined]
    async with maker() as session:
        dispatched = await OutboxDispatcher(session).dispatch_pending()
        assert dispatched == 1
    async with maker() as session:
        unpublished = list(
            (
                await session.execute(
                    select(OutboxEvent).where(OutboxEvent.published_at.is_(None))
                )
            )
            .scalars()
            .all()
        )
    assert unpublished == []
