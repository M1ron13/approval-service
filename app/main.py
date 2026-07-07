from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1.routes import router as v1_router
from app.config import get_settings
from app.db import dispose_engine, get_sessionmaker, init_engine
from app.errors import register_exception_handlers
from app.logging import configure_logging, get_logger
from app.middleware.request_context import RequestContextMiddleware

logger = get_logger("app")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    init_engine(settings)
    logger.info("app.startup", app_name=settings.app_name, env=settings.env)
    try:
        yield
    finally:
        await dispose_engine()
        logger.info("app.shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    @app.get("/health", include_in_schema=True)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> JSONResponse:
        try:
            sessionmaker = get_sessionmaker()
            async with sessionmaker() as session:
                await session.execute(text("SELECT 1"))
        except Exception:
            logger.warning("ready.db_unreachable")
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return JSONResponse(status_code=200, content={"status": "ready"})

    app.include_router(v1_router)
    return app


app = create_app()
