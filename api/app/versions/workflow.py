"""Version states and the moves between them (report Fig 4.1, states agreed 2026-12-07).

    Draft --submit--> Submitted --approve--> Approved --supersede--> Superseded
                                \\--return_for_changes--> Returned

A new Draft is a new version row (`based_on` the old one), not a move of the old
version, so it is checked by `can_start_new_draft` instead of a transition.
"""

from enum import StrEnum
from typing import Any

from statemachine import State, StateChart
from statemachine.exceptions import TransitionNotAllowed


class VersionState(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    RETURNED = "returned"
    SUPERSEDED = "superseded"


class NotAllowed(Exception):
    """The move is not in the workflow, or its condition is not met (HTTP 409)."""


class VersionWorkflow(StateChart):
    allow_event_without_transition = False

    draft = State(value=VersionState.DRAFT, initial=True)
    submitted = State(value=VersionState.SUBMITTED)
    approved = State(value=VersionState.APPROVED)
    returned = State(value=VersionState.RETURNED, final=True)
    superseded = State(value=VersionState.SUPERSEDED, final=True)

    submit = draft.to(submitted)
    # A document with unresolved gaps must not be approved (spec section 3).
    approve = submitted.to(approved, cond="has_no_open_gaps")
    return_for_changes = submitted.to(returned)
    supersede = approved.to(superseded)

    def has_no_open_gaps(self, open_gaps: int = 0) -> bool:
        return open_gaps == 0


def move(version: Any, event: str, **context: Any) -> None:
    """Apply `event` to `version.state`, or raise NotAllowed and leave it unchanged."""
    if event not in {known.id for known in VersionWorkflow.events}:
        raise NotAllowed(f"unknown event {event!r}")
    workflow = VersionWorkflow(model=version, state_field="state")
    try:
        workflow.send(event, **context)
    except TransitionNotAllowed as error:
        raise NotAllowed(f"{event!r} not allowed from {version.state!r}") from error


def can_start_new_draft(state: VersionState | str) -> bool:
    return state in (VersionState.RETURNED, VersionState.APPROVED)
