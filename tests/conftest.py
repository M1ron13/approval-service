from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import create_app


@pytest_asyncio.fixture
async def sessionmaker() -> AsyncIterator[async_sessionmaker]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    yield maker
    await engine.dispose()


@pytest_asyncio.fixture
async def client(sessionmaker: async_sessionmaker) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _get_session() -> AsyncIterator:
        async with sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        c._sessionmaker = sessionmaker  # type: ignore[attr-defined]
        yield c


def auth_headers(
    *,
    workspace: str,
    user: str = "usr_actor",
    scopes: str = "approval:read,approval:create,approval:decide,approval:cancel",
    idempotency_key: str | None = None,
) -> dict[str, str]:
    headers = {
        "X-Workspace-Id": workspace,
        "X-User-Id": user,
        "X-Actions": scopes,
    }
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return headers


def new_key() -> str:
    return str(uuid.uuid4())


def create_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "sourceType": "publication",
        "sourceId": "pub_123",
        "title": "Instagram reel draft",
        "description": "Needs final approval",
        "reviewerUserIds": ["usr_1", "usr_2"],
    }
    payload.update(overrides)
    return payload


def base_url(workspace: str) -> str:
    return f"/api/v1/workspaces/{workspace}/approval-requests"
