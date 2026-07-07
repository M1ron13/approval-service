from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from fastapi import Request

from app.errors import BadRequest, IdempotencyConflict
from app.models import IdempotencyKey
from app.repositories import IdempotencyRepository

IDEMPOTENCY_HEADER = "Idempotency-Key"


@dataclass(frozen=True)
class IdempotencyContext:
    key: str
    method: str
    path: str
    request_hash: str


def compute_request_hash(raw_body: bytes) -> str:
    return hashlib.sha256(raw_body).hexdigest()


async def build_context(request: Request, *, required: bool) -> IdempotencyContext | None:
    """Extract the idempotency context from the request.

    Returns None when no key is supplied and it is not required. Raises
    validation_error (400) when the key is required but missing.
    """
    key = request.headers.get(IDEMPOTENCY_HEADER)
    if not key:
        if required:
            raise BadRequest("Idempotency-Key header is required")
        return None
    raw = await request.body()
    return IdempotencyContext(
        key=key,
        method=request.method,
        path=request.url.path,
        request_hash=compute_request_hash(raw),
    )


async def find_replay(
    repo: IdempotencyRepository,
    *,
    workspace_id: str,
    ctx: IdempotencyContext,
) -> IdempotencyKey | None:
    """Return a stored response for an exact replay, else None.

    Same key + same request hash -> the stored record (safe replay).
    Same key + different request hash -> idempotency_conflict (409).
    """
    existing = await repo.get(
        workspace_id=workspace_id, key=ctx.key, method=ctx.method, path=ctx.path
    )
    if existing is None:
        return None
    if existing.request_hash != ctx.request_hash:
        raise IdempotencyConflict("Idempotency-Key reused with a different request body")
    return existing


def persist(
    repo: IdempotencyRepository,
    *,
    workspace_id: str,
    ctx: IdempotencyContext,
    response_status: int,
    response_body: dict[str, Any],
) -> None:
    """Store the response under the key inside the caller's transaction."""
    repo.add(
        workspace_id=workspace_id,
        key=ctx.key,
        method=ctx.method,
        path=ctx.path,
        request_hash=ctx.request_hash,
        response_status=response_status,
        response_body=response_body,
    )
