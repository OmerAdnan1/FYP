"""import_transcript saves a whole meeting once, for the right organization, or nothing at all."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.auth.session import SessionUser, load_session_user
from app.counterparts.models import Counterpart
from app.errors import NotFound
from app.meetings.checks import TranscriptRefused
from app.meetings.models import (
    Meeting,
    MeetingParticipant,
    MeetingReferenceNotes,
    TranscriptSegment,
    TranscriptVersion,
)
from app.meetings.service import (
    ImportResult,
    ReferenceNotes,
    import_transcript,
    transcript_fingerprint,
)
from quorum_contracts.meetings import (
    CommonTranscript,
    MeetingSource,
    Participant,
)
from quorum_contracts.meetings import (
    TranscriptSegment as SegmentIn,
)

LINES = [
    ("Sara", "Thanks for joining. We want to agree the onboarding plan for Beta today."),
    ("Bilal", "Alpha can start the onboarding in four weeks if the contract is signed."),
    ("Sara", "That works for us, but we need the training material before the first session."),
]

SPANISH = (
    "Gracias por venir. Queremos acordar el plan de incorporación para Beta hoy, "
    "pero necesitamos el material de formación antes de la primera sesión del curso."
)


def _transcript(lines: list[tuple[str, str]] = LINES) -> CommonTranscript:
    return CommonTranscript(
        title="Alpha and Beta onboarding call",
        held_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        participants=[
            Participant(name="Sara", email="sara@alpha.example"),
            Participant(name="Bilal"),
        ],
        segments=[
            SegmentIn(speaker_label=speaker, start_ms=i * 5000, end_ms=i * 5000 + 4000, text=text)
            for i, (speaker, text) in enumerate(lines)
        ],
    )


def _user(db: Session, user: User) -> SessionUser:
    session_user = load_session_user(db, user.id)
    assert session_user is not None
    return session_user


def _counterpart(db: Session, org: Organization, name: str = "Beta Manufacturing") -> Counterpart:
    counterpart = Counterpart(org_id=org.id, name=name)
    db.add(counterpart)
    db.flush()
    return counterpart


def _import(db: Session, user: SessionUser, counterpart: Counterpart, **changes):
    fields = {
        "counterpart_id": counterpart.id,
        "source": MeetingSource.FIREFLIES,
        "external_id": "ff-001",
        "transcript": _transcript(),
        "reference_notes": None,
    }
    fields.update(changes)
    return import_transcript(db, user, **fields)


def _count(db: Session, table, org: Organization) -> int:
    """Rows of one organization only: the test database may hold other data."""
    return db.scalar(select(func.count()).select_from(table).where(table.org_id == org.id))


def test_import_saves_meeting_with_transcript_version_1(
    db: Session, alpha: Organization, alpha_author: User
) -> None:
    user = _user(db, alpha_author)
    counterpart = _counterpart(db, alpha)
    notes = ReferenceNotes(overview="Onboarding plan agreed.", action_items=["Send schedule"])

    result = _import(db, user, counterpart, reference_notes=notes)

    assert result.already_imported is False
    meeting = db.get(Meeting, result.meeting_id)
    assert meeting is not None
    assert (meeting.org_id, meeting.owner_id, meeting.counterpart_id) == (
        alpha.id,
        alpha_author.id,
        counterpart.id,
    )
    assert (meeting.state, meeting.source, meeting.external_id) == (
        "imported",
        "fireflies",
        "ff-001",
    )
    version = db.scalar(select(TranscriptVersion).where(TranscriptVersion.meeting_id == meeting.id))
    assert (version.version_no, version.source, version.org_id) == (1, "fireflies", alpha.id)
    assert version.char_count == sum(len(text) for _, text in LINES)
    segments = db.scalars(
        select(TranscriptSegment)
        .where(TranscriptSegment.transcript_version_id == version.id)
        .order_by(TranscriptSegment.position)
    ).all()
    assert [(s.position, s.speaker_label, s.text) for s in segments] == [
        (i, speaker, text) for i, (speaker, text) in enumerate(LINES)
    ]
    participants = db.scalars(
        select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)
    ).all()
    assert sorted((p.name, p.email) for p in participants) == [
        ("Bilal", None),
        ("Sara", "sara@alpha.example"),
    ]
    saved_notes = db.scalar(
        select(MeetingReferenceNotes).where(MeetingReferenceNotes.meeting_id == meeting.id)
    )
    assert (saved_notes.overview, saved_notes.action_items) == (
        "Onboarding plan agreed.",
        ["Send schedule"],
    )


def test_same_external_id_is_not_imported_twice(
    db: Session, alpha: Organization, alpha_author: User
) -> None:
    user = _user(db, alpha_author)
    counterpart = _counterpart(db, alpha)
    first = _import(db, user, counterpart)

    second = _import(db, user, counterpart)

    assert second.already_imported is True
    assert second.meeting_id == first.meeting_id
    assert _count(db, Meeting, alpha) == 1
    assert _count(db, TranscriptVersion, alpha) == 1


def test_counterpart_from_other_org_is_refused(
    db: Session, alpha: Organization, alpha_author: User, beta: Organization
) -> None:
    beta_counterpart = _counterpart(db, beta, "Alpha Systems")

    with pytest.raises(NotFound):
        _import(db, _user(db, alpha_author), beta_counterpart)

    assert _count(db, Meeting, alpha) == 0


@pytest.mark.parametrize(
    ("lines", "code"),
    [
        ([("Sara", "x" * 200_001)], "too_long"),
        ([("Sara", SPANISH)], "not_english"),
    ],
    ids=["too_long", "not_english"],
)
def test_refused_transcript_saves_nothing(
    db: Session, alpha: Organization, alpha_author: User, lines, code: str
) -> None:
    with pytest.raises(TranscriptRefused) as refused:
        _import(db, _user(db, alpha_author), _counterpart(db, alpha), transcript=_transcript(lines))

    assert refused.value.code == code
    assert _count(db, Meeting, alpha) == 0
    assert _count(db, TranscriptSegment, alpha) == 0


def test_other_org_can_import_the_same_meeting(
    db: Session, alpha: Organization, alpha_author: User, beta: Organization, beta_author: User
) -> None:
    alpha_result = _import(db, _user(db, alpha_author), _counterpart(db, alpha))

    beta_result = _import(db, _user(db, beta_author), _counterpart(db, beta, "Alpha Systems"))

    assert beta_result.already_imported is False
    assert beta_result.meeting_id != alpha_result.meeting_id
    assert db.get(Meeting, beta_result.meeting_id).org_id == beta.id


def _split_differently() -> list[tuple[str, str]]:
    """The LINES words cut into other lines, with other case and punctuation (like captions)."""
    words = " ".join(text for _, text in LINES).split()
    return [("Speaker 1", " ".join(words[:7]).upper()), ("Speaker 2", " ".join(words[7:]) + "!!")]


def test_fingerprint_ignores_times_speakers_case_punctuation_and_line_breaks() -> None:
    other = _transcript(_split_differently())

    assert transcript_fingerprint(other) == transcript_fingerprint(_transcript())


def test_fingerprint_changes_when_a_word_changes() -> None:
    changed = [*LINES[:2], ("Sara", LINES[2][1].replace("training", "sales"))]

    assert transcript_fingerprint(_transcript(changed)) != transcript_fingerprint(_transcript())


def test_same_words_from_another_source_is_not_imported_twice(
    db: Session, alpha: Organization, alpha_author: User
) -> None:
    user = _user(db, alpha_author)
    counterpart = _counterpart(db, alpha)
    first = _import(db, user, counterpart)

    again = _import(
        db,
        user,
        counterpart,
        source=MeetingSource.UPLOAD,
        external_id="sha-of-the-file",
        transcript=_transcript(_split_differently()),
    )

    assert again == ImportResult(first.meeting_id, already_imported=True)
    assert _count(db, Meeting, alpha) == 1


def test_same_words_in_another_org_is_its_own_meeting(
    db: Session, alpha: Organization, beta: Organization, alpha_author: User, beta_author: User
) -> None:
    _import(db, _user(db, alpha_author), _counterpart(db, alpha))

    result = _import(
        db,
        _user(db, beta_author),
        _counterpart(db, beta, "Alpha Systems"),
        source=MeetingSource.UPLOAD,
        external_id="sha-of-the-file",
    )

    assert result.already_imported is False
    assert (_count(db, Meeting, alpha), _count(db, Meeting, beta)) == (1, 1)
