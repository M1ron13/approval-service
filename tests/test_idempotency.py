from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import func, select

from app.models import ApprovalRequest
from tests.conftest import auth_headers, base_url, create_payload, new_key


async def _count_requests(client: AsyncClient, ws: str) -> int:
    maker = client._sessionmaker  # type: ignore[attr-defined]
    async with maker() as session:
        stmt = select(func.count()).select_from(ApprovalRequest).where(
            ApprovalRequest.workspace_id == ws
        )
        return int((await session.execute(stmt)).scalar_one())


async def test_same_key_same_body_is_single_row(client: AsyncClient) -> None:
    ws = "ws_a"
    key = new_key()
    payload = create_payload()
    first = await client.post(
        base_url(ws), json=payload, headers=auth_headers(workspace=ws, idempotency_key=key)
    )
    second = await client.post(
        base_url(ws), json=payload, headers=auth_headers(workspace=ws, idempotency_key=key)
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json() == second.json()  # identical response verbatim
    assert await _count_requests(client, ws) == 1


async def test_same_key_different_body_conflicts(client: AsyncClient) -> None:
    ws = "ws_a"
    key = new_key()
    await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=key),
    )
    conflict = await client.post(
        base_url(ws),
        json=create_payload(title="A different title"),
        headers=auth_headers(workspace=ws, idempotency_key=key),
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"
    assert await _count_requests(client, ws) == 1


async def test_missing_key_on_create_is_400(client: AsyncClient) -> None:
    ws = "ws_a"
    resp = await client.post(
        base_url(ws), json=create_payload(), headers=auth_headers(workspace=ws)
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "validation_error"
