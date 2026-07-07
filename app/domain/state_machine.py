from __future__ import annotations

from app.domain.enums import Action, EventType, RequestStatus

# Terminal statuses are immutable once reached.
TERMINAL_STATUSES: frozenset[RequestStatus] = frozenset(
    {RequestStatus.approved, RequestStatus.rejected, RequestStatus.cancelled}
)

# Explicit transition table: current status -> allowed target statuses.
ALLOWED_TRANSITIONS: dict[RequestStatus, frozenset[RequestStatus]] = {
    RequestStatus.pending: frozenset(
        {RequestStatus.approved, RequestStatus.rejected, RequestStatus.cancelled}
    ),
    RequestStatus.approved: frozenset(),
    RequestStatus.rejected: frozenset(),
    RequestStatus.cancelled: frozenset(),
}

# Target status -> (action, event) it produces.
TRANSITION_META: dict[RequestStatus, tuple[Action, EventType]] = {
    RequestStatus.approved: (Action.approved, EventType.approved),
    RequestStatus.rejected: (Action.rejected, EventType.rejected),
    RequestStatus.cancelled: (Action.cancelled, EventType.cancelled),
}


class IllegalTransition(Exception):
    """Raised when a status transition is not permitted (maps to HTTP 409)."""

    def __init__(self, current: RequestStatus, target: RequestStatus) -> None:
        super().__init__(f"Cannot transition from {current} to {target}")
        self.current = current
        self.target = target


def assert_transition(current: RequestStatus, target: RequestStatus) -> None:
    """Raise IllegalTransition unless current -> target is allowed."""
    if target not in ALLOWED_TRANSITIONS.get(current, frozenset()):
        raise IllegalTransition(current, target)


def action_for(target: RequestStatus) -> Action:
    return TRANSITION_META[target][0]


def event_for(target: RequestStatus) -> EventType:
    return TRANSITION_META[target][1]
