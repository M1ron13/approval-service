from __future__ import annotations

import json

import structlog
from httpx import AsyncClient

from app.logging import redaction_processor
from tests.conftest import auth_headers, base_url, create_payload, new_key

FORBIDDEN_KEYS = {
    "token",
    "secret",
    "password",
    "email",
    "authorization",
    "url",
    "payload",
    "key",
}


def test_redaction_processor_scrubs_sensitive_keys() -> None:
    event = {
        "event": "x",
        "access_token": "abc",
        "user_email": "a@b.com",
        "nested": {"api_key": "k", "safe": "ok"},
        "list": [{"password": "p"}],
    }
    out = redaction_processor(None, "info", event)
    assert out["access_token"] == "***redacted***"
    assert out["user_email"] == "***redacted***"
    assert out["nested"]["api_key"] == "***redacted***"
    assert out["nested"]["safe"] == "ok"
    assert out["list"][0]["password"] == "***redacted***"


async def test_response_body_has_no_forbidden_keys(client: AsyncClient) -> None:
    ws = "ws_a"
    resp = await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    body = resp.json()
    for k in body:
        assert k.lower() not in FORBIDDEN_KEYS


async def test_logged_events_are_redacted(
    client: AsyncClient, capsys
) -> None:
    # ensure structlog is configured to emit to stdout via std logging
    ws = "ws_a"
    await client.post(
        base_url(ws),
        json=create_payload(),
        headers=auth_headers(workspace=ws, idempotency_key=new_key()),
    )
    # emit an event carrying a sensitive field through the configured pipeline
    logger = structlog.get_logger("test")
    logger.info("probe", authorization="Bearer secret-value", request_id="rid")
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    # the sensitive value must never appear; the key is redacted
    assert "Bearer secret-value" not in combined
    if combined.strip():
        # any JSON lines that parse must not contain forbidden keys in the clear
        for line in combined.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            assert obj.get("authorization") in (None, "***redacted***")
