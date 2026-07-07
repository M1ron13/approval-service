from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._types import JsonB, TimestampTz, utcnow


class OutboxEvent(Base):
    """Transactional outbox: written in the same tx as the mutation."""

    __tablename__ = "outbox_events"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[str] = mapped_column(sa.Text, nullable=False, index=True)
    aggregate_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    event_type: Mapped[str] = mapped_column(sa.Text, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonB, nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        TimestampTz, nullable=False, default=utcnow
    )
    published_at: Mapped[dt.datetime | None] = mapped_column(TimestampTz, nullable=True)
