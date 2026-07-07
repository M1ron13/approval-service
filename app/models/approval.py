from __future__ import annotations

import datetime as dt
import uuid

import sqlalchemy as sa
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.domain.enums import RequestStatus, SourceType
from app.models._types import TimestampTz, utcnow


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[str] = mapped_column(sa.Text, nullable=False, index=True)
    source_type: Mapped[SourceType] = mapped_column(
        sa.Enum(SourceType, name="source_type"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(sa.Text, nullable=False)
    title: Mapped[str] = mapped_column(sa.Text, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    status: Mapped[RequestStatus] = mapped_column(
        sa.Enum(RequestStatus, name="request_status"),
        nullable=False,
        default=RequestStatus.pending,
    )
    created_by: Mapped[str] = mapped_column(sa.Text, nullable=False)
    resolved_by: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    resolved_at: Mapped[dt.datetime | None] = mapped_column(TimestampTz, nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        TimestampTz, nullable=False, default=utcnow
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        TimestampTz, nullable=False, default=utcnow, onupdate=utcnow
    )

    reviewers: Mapped[list[ApprovalReviewer]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        sa.UniqueConstraint("workspace_id", "id", name="uq_approval_requests_ws_id"),
    )


class ApprovalReviewer(Base):
    __tablename__ = "approval_reviewers"

    request_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid,
        ForeignKey("approval_requests.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[str] = mapped_column(sa.Text, primary_key=True)

    request: Mapped[ApprovalRequest] = relationship(back_populates="reviewers")
