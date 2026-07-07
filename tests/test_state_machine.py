from __future__ import annotations

import pytest

from app.domain.enums import Action, EventType, RequestStatus
from app.domain.state_machine import (
    IllegalTransition,
    action_for,
    assert_transition,
    event_for,
)

TERMINAL = [RequestStatus.approved, RequestStatus.rejected, RequestStatus.cancelled]


@pytest.mark.parametrize("target", TERMINAL)
def test_pending_to_terminal_allowed(target: RequestStatus) -> None:
    assert_transition(RequestStatus.pending, target)  # must not raise


@pytest.mark.parametrize("current", TERMINAL)
@pytest.mark.parametrize("target", TERMINAL + [RequestStatus.pending])
def test_terminal_to_any_illegal(
    current: RequestStatus, target: RequestStatus
) -> None:
    with pytest.raises(IllegalTransition):
        assert_transition(current, target)


def test_action_and_event_mapping() -> None:
    assert action_for(RequestStatus.approved) is Action.approved
    assert action_for(RequestStatus.rejected) is Action.rejected
    assert action_for(RequestStatus.cancelled) is Action.cancelled
    assert event_for(RequestStatus.approved) is EventType.approved
    assert event_for(RequestStatus.rejected) is EventType.rejected
    assert event_for(RequestStatus.cancelled) is EventType.cancelled
