from __future__ import annotations

from httpx import AsyncClient

from tests.conftest import auth_headers, base_url, create_payload, new_key


async def test_missing_headers_is_401(client: AsyncClient) -> None:
    resp = await client.get(base_url("ws_a"))
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


async def test_missing_scope_is_403(client: AsyncClient) -> None:
    # has read but not create
    resp = await client.post(
        base_url("ws_a"),
        json=create_payload(),
        headers=auth_headers(
            workspace="ws_a", scopes="approval:read", idempotency_key=new_key()
        ),
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


async def test_workspace_header_mismatch_is_403(client: AsyncClient) -> None:
    headers = auth_headers(workspace="ws_other")
    resp = await client.get(base_url("ws_a"), headers=headers)
    assert resp.status_code == 403


async def test_cancel_needs_cancel_scope(client: AsyncClient) -> None:
    ws = "ws_a"
    created = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    rid = created.json()["id"]
    # decide scope is not enough to cancel
    resp = await client.post(
        f"{base_url(ws)}/{rid}/cancel",
        json={"reason": "x"},
        headers=auth_headers(workspace=ws, scopes="approval:decide"),
    )
    assert resp.status_code == 403
