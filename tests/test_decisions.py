from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.conftest import auth_headers, base_url, create_payload, new_key


async def _create(client: AsyncClient, ws: str) -> str:
    resp = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_approve_sets_resolution(client: AsyncClient) -> None:
    ws = "ws_a"
    rid = await _create(client, ws)
    resp = await client.post(
        f"{base_url(ws)}/{rid}/approve",
        json={"comment": "Approved"},
        headers=auth_headers(workspace=ws),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "approved"
    assert body["resolvedBy"] == "usr_actor"
    assert body["resolutionNote"] == "Approved"
    assert body["resolvedAt"] is not None


async def test_reject_requires_reason(client: AsyncClient) -> None:
    ws = "ws_a"
    rid = await _create(client, ws)
    resp = await client.post(
        f"{base_url(ws)}/{rid}/reject", json={}, headers=auth_headers(workspace=ws)
    )
    assert resp.status_code == 422


async def test_double_approve_conflicts(client: AsyncClient) -> None:
    ws = "ws_a"
    rid = await _create(client, ws)
    first = await client.post(
        f"{base_url(ws)}/{rid}/approve", json={}, headers=auth_headers(workspace=ws)
    )
    assert first.status_code == 200
    again = await client.post(
        f"{base_url(ws)}/{rid}/approve", json={}, headers=auth_headers(workspace=ws)
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"


# every terminal -> other-terminal path must be 409
_FIRST = [
    ("approve", {"comment": "ok"}),
    ("reject", {"reason": "no"}),
    ("cancel", {"reason": "gone"}),
]
_SECOND = [
    ("approve", {"comment": "ok"}),
    ("reject", {"reason": "no"}),
    ("cancel", {"reason": "gone"}),
]


@pytest.mark.parametrize("first,first_body", _FIRST)
@pytest.mark.parametrize("second,second_body", _SECOND)
async def test_terminal_to_other_is_409(
    client: AsyncClient,
    first: str,
    first_body: dict,
    second: str,
    second_body: dict,
) -> None:
    ws = "ws_a"
    rid = await _create(client, ws)
    r1 = await client.post(
        f"{base_url(ws)}/{rid}/{first}", json=first_body, headers=auth_headers(workspace=ws)
    )
    assert r1.status_code == 200
    r2 = await client.post(
        f"{base_url(ws)}/{rid}/{second}",
        json=second_body,
        headers=auth_headers(workspace=ws),
    )
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "conflict"


async def test_decide_on_missing_request_is_404(client: AsyncClient) -> None:
    ws = "ws_a"
    resp = await client.post(
        f"{base_url(ws)}/{new_key()}/approve",
        json={},
        headers=auth_headers(workspace=ws),
    )
    assert resp.status_code == 404
