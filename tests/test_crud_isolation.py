from __future__ import annotations

from httpx import AsyncClient

from tests.conftest import auth_headers, base_url, create_payload, new_key


async def test_create_appears_in_list(client: AsyncClient) -> None:
    ws = "ws_a"
    resp = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["workspaceId"] == ws
    assert body["reviewerUserIds"] == ["usr_1", "usr_2"]
    request_id = body["id"]

    listed = await client.get(base_url(ws), headers=auth_headers(workspace=ws))
    assert listed.status_code == 200
    data = listed.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == request_id


async def test_get_one(client: AsyncClient) -> None:
    ws = "ws_a"
    created = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    rid = created.json()["id"]
    got = await client.get(f"{base_url(ws)}/{rid}", headers=auth_headers(workspace=ws))
    assert got.status_code == 200
    assert got.json()["id"] == rid


async def test_workspace_isolation_returns_404(client: AsyncClient) -> None:
    # ws A creates a request.
    created = await client.post(
        base_url("ws_a"),
        json=create_payload(),
        headers=auth_headers(workspace="ws_a", idempotency_key=new_key()),
    )
    rid = created.json()["id"]

    # ws B must not see it: 404, never 403 (no existence leak).
    got = await client.get(
        f"{base_url('ws_b')}/{rid}", headers=auth_headers(workspace="ws_b")
    )
    assert got.status_code == 404
    assert got.json()["error"]["code"] == "not_found"

    # ws B list is empty even though ws A has one.
    listed = await client.get(base_url("ws_b"), headers=auth_headers(workspace="ws_b"))
    assert listed.json()["total"] == 0


async def test_create_rejects_duplicate_reviewers(client: AsyncClient) -> None:
    ws = "ws_a"
    resp = await client.post(
        base_url(ws),
        json=create_payload(reviewerUserIds=["usr_1", "usr_1"]),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"


async def test_list_status_filter(client: AsyncClient) -> None:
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
    pending = await client.get(
        f"{base_url(ws)}?status=pending", headers=auth_headers(workspace=ws)
    )
    assert pending.json()["total"] == 0
    approved = await client.get(
        f"{base_url(ws)}?status=approved", headers=auth_headers(workspace=ws)
    )
    assert approved.json()["total"] == 1
