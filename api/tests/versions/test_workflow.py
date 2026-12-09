from dataclasses import dataclass

import pytest

from app.versions.workflow import NotAllowed, VersionState, can_start_new_draft, move


@dataclass
class FakeVersion:
    state: str = VersionState.DRAFT


def test_draft_is_submitted():
    version = FakeVersion()

    move(version, "submit")

    assert version.state == VersionState.SUBMITTED


def test_submitted_is_approved_or_returned():
    approved = FakeVersion(state=VersionState.SUBMITTED)
    returned = FakeVersion(state=VersionState.SUBMITTED)

    move(approved, "approve", open_gaps=0)
    move(returned, "return_for_changes")

    assert approved.state == VersionState.APPROVED
    assert returned.state == VersionState.RETURNED


def test_a_version_with_open_gaps_cannot_be_approved():
    version = FakeVersion(state=VersionState.SUBMITTED)

    with pytest.raises(NotAllowed):
        move(version, "approve", open_gaps=2)
    assert version.state == VersionState.SUBMITTED


def test_approved_is_superseded():
    version = FakeVersion(state=VersionState.APPROVED)

    move(version, "supersede")

    assert version.state == VersionState.SUPERSEDED


@pytest.mark.parametrize(
    ("state", "event"),
    [
        (VersionState.DRAFT, "approve"),
        (VersionState.DRAFT, "supersede"),
        (VersionState.SUBMITTED, "submit"),
        (VersionState.APPROVED, "submit"),
        (VersionState.RETURNED, "approve"),
        (VersionState.SUPERSEDED, "submit"),
    ],
)
def test_transitions_not_in_the_workflow_are_refused(state: VersionState, event: str):
    version = FakeVersion(state=state)

    with pytest.raises(NotAllowed):
        move(version, event, open_gaps=0)
    assert version.state == state


def test_unknown_event_is_refused():
    with pytest.raises(NotAllowed):
        move(FakeVersion(), "publish")


@pytest.mark.parametrize(
    ("state", "allowed"),
    [
        (VersionState.DRAFT, False),
        (VersionState.SUBMITTED, False),
        (VersionState.RETURNED, True),
        (VersionState.APPROVED, True),
        (VersionState.SUPERSEDED, False),
    ],
)
def test_new_drafts_start_only_from_returned_or_approved(state: VersionState, allowed: bool):
    assert can_start_new_draft(state) is allowed
