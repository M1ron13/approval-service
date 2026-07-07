from __future__ import annotations

from enum import StrEnum


class SourceType(StrEnum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class RequestStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class Action(StrEnum):
    """Audit actions == scopes granularity for mutations."""

    created = "created"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class Scope(StrEnum):
    """Authorization scopes carried in the X-Actions header."""

    read = "approval:read"
    create = "approval:create"
    decide = "approval:decide"
    cancel = "approval:cancel"


class EventType(StrEnum):
    created = "approval_request.created"
    approved = "approval_request.approved"
    rejected = "approval_request.rejected"
    cancelled = "approval_request.cancelled"
