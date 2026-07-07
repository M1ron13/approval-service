from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Path, Request

from app.domain.enums import Scope
from app.errors import Forbidden, Unauthorized


@dataclass(frozen=True)
class Principal:
    """Resolved caller identity from trusted local headers (auth stub)."""

    user_id: str
    workspace_id: str
    scopes: frozenset[str]


def _parse_scopes(raw: str | None) -> frozenset[str]:
    if not raw:
        return frozenset()
    return frozenset(s.strip() for s in raw.split(",") if s.strip())


async def get_principal(
    request: Request,
    workspace_id: str = Path(...),
) -> Principal:
    """Resolve the caller from X-* headers and bind it to the path workspace.

    Missing/empty auth headers on a protected route -> 401.
    X-Workspace-Id mismatching the path workspace -> 403.
    """
    header_ws = request.headers.get("X-Workspace-Id")
    user_id = request.headers.get("X-User-Id")
    actions_raw = request.headers.get("X-Actions")

    if not header_ws or not user_id or not actions_raw:
        raise Unauthorized("Missing authentication headers")

    if header_ws != workspace_id:
        raise Forbidden("Workspace mismatch")

    return Principal(
        user_id=user_id,
        workspace_id=workspace_id,
        scopes=_parse_scopes(actions_raw),
    )


def require(scope: Scope):  # type: ignore[no-untyped-def]
    """Return a dependency asserting `scope` is present in the caller's X-Actions."""

    async def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        if scope.value not in principal.scopes:
            raise Forbidden(f"Missing required scope: {scope.value}")
        return principal

    return _dep
