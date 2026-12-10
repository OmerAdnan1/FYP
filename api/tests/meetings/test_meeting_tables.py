"""The database itself refuses meeting data that breaks the rules (migration 0010)."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.counterparts.models import Counterpart
from app.meetings.models import Meeting, TranscriptSegment, TranscriptVersion

HELD_AT = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _counterpart(db: Session, org: Organization, name: str = "Beta Manufacturing") -> Counterpart:
    counterpart = Counterpart(org_id=org.id, name=name)
    db.add(counterpart)
    db.flush()
    return counterpart


def _meeting(db: Session, owner: User, counterpart_id: uuid.UUID | None, **changes) -> Meeting:
    fields = {
        "org_id": owner.org_id,
        "counterpart_id": counterpart_id,
        "owner_id": owner.id,
        "title": "Alpha and Beta onboarding call",
        "held_at": HELD_AT,
        "state": "imported",
        "source": "fireflies",
        "external_id": "ff-001",
        "content_hash": "0" * 64,
    }
    fields.update(changes)
    meeting = Meeting(**fields)
    db.add(meeting)
    return meeting


def _version_with_segment(db: Session, meeting: Meeting, owner: User, **segment) -> None:
    version = TranscriptVersion(
        org_id=meeting.org_id,
        meeting_id=meeting.id,
        version_no=1,
        source="fireflies",
        created_by=owner.id,
        char_count=6,
    )
    db.add(version)
    db.flush()
    fields = {"start_ms": 0, "end_ms": 1500}
    fields.update(segment)
    db.add(
        TranscriptSegment(
            org_id=meeting.org_id,
            transcript_version_id=version.id,
            position=0,
            speaker_label="Speaker 1",
            text="Hello.",
            **fields,
        )
    )


def test_meeting_needs_a_counterpart(db: Session, alpha_author: User) -> None:
    _meeting(db, alpha_author, counterpart_id=None)

    with pytest.raises(IntegrityError):
        db.flush()


def test_same_external_id_cannot_be_saved_twice_in_one_org(
    db: Session, alpha: Organization, alpha_author: User, beta: Organization, beta_author: User
) -> None:
    _meeting(db, alpha_author, _counterpart(db, alpha).id)
    # Another organization may import a meeting with the same Fireflies id.
    _meeting(db, beta_author, _counterpart(db, beta, "Alpha Systems").id)
    db.flush()

    _meeting(db, alpha_author, _counterpart(db, alpha, "Gamma Ltd").id)

    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize("field", ["state", "source"])
def test_unknown_state_or_source_is_refused(
    db: Session, alpha: Organization, alpha_author: User, field: str
) -> None:
    _meeting(db, alpha_author, _counterpart(db, alpha).id, **{field: "made_up"})

    with pytest.raises(IntegrityError):
        db.flush()


def test_segment_cannot_end_before_it_starts(
    db: Session, alpha: Organization, alpha_author: User
) -> None:
    meeting = _meeting(db, alpha_author, _counterpart(db, alpha).id)
    db.flush()
    _version_with_segment(db, meeting, alpha_author, start_ms=2000, end_ms=1000)

    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_a_meeting_deletes_its_transcript(
    db: Session, alpha: Organization, alpha_author: User
) -> None:
    meeting = _meeting(db, alpha_author, _counterpart(db, alpha).id)
    db.flush()
    _version_with_segment(db, meeting, alpha_author)
    db.flush()

    version_ids = db.scalars(
        select(TranscriptVersion.id).where(TranscriptVersion.meeting_id == meeting.id)
    ).all()
    assert len(version_ids) == 1

    db.delete(meeting)
    db.flush()

    # Only this meeting's rows: the database may also hold other meetings.
    versions_left = db.scalar(
        select(func.count())
        .select_from(TranscriptVersion)
        .where(TranscriptVersion.id.in_(version_ids))
    )
    segments_left = db.scalar(
        select(func.count())
        .select_from(TranscriptSegment)
        .where(TranscriptSegment.transcript_version_id.in_(version_ids))
    )
    assert (versions_left, segments_left) == (0, 0)
