from __future__ import annotations

import datetime as dt
import uuid

from pydantic import Field, field_validator

from app.domain.enums import RequestStatus, SourceType
from app.schemas.base import CamelModel


class CreateApprovalRequest(CamelModel):
    source_type: SourceType
    source_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str | None = None
    reviewer_user_ids: list[str] = Field(default_factory=list)

    @field_validator("title", "source_id")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty")
        return v

    @field_validator("reviewer_user_ids")
    @classmethod
    def _unique_reviewers(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("reviewerUserIds must be unique")
        return v


class ApproveBody(CamelModel):
    comment: str | None = None


class RejectBody(CamelModel):
    reason: str = Field(min_length=1)


class CancelBody(CamelModel):
    reason: str = Field(min_length=1)


class ApprovalRequestResponse(CamelModel):
    """Explicit whitelist of fields returned to clients."""

    id: uuid.UUID
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    description: str | None
    status: RequestStatus
    created_by: str
    resolved_by: str | None
    resolved_at: dt.datetime | None
    resolution_note: str | None
    reviewer_user_ids: list[str]
    created_at: dt.datetime
    updated_at: dt.datetime


class ListResponse(CamelModel):
    items: list[ApprovalRequestResponse]
    total: int
