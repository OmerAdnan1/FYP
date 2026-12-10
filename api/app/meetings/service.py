"""Save meetings. Fireflies import and upload both end in `import_transcript`.

Every query filters on the user's organization (AGENTS.md rule 1). Logs carry ids, codes and
counts only, never transcript text (rule 8).
"""

import hashlib
import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.counterparts.service import get_counterpart
from app.meetings.checks import check_transcript
from app.meetings.models import (
    Meeting,
    MeetingParticipant,
    MeetingReferenceNotes,
    TranscriptSegment,
    TranscriptVersion,
)
from quorum_contracts.meetings import (
    CommonTranscript,
    FirefliesMeeting,
    MeetingSource,
    MeetingState,
)

logger = logging.getLogger(__name__)

# The most Fireflies returns in one call: one request, and any of the last 50 meetings can be
# imported even when the newest ones already were.
FIREFLIES_LIST_LIMIT = 50


@dataclass(frozen=True)
class ReferenceNotes:
    """Fireflies' own summary and action items: kept for reference, never outcomes or evidence."""

    overview: str | None
    action_items: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ImportResult:
    meeting_id: uuid.UUID
    already_imported: bool  # true: this source and external id were saved before


class FirefliesLister(Protocol):
    """What listing needs from a Fireflies client (real or fake, see fireflies.py)."""

    def list_recent(self, limit: int) -> list[FirefliesMeeting]: ...


def list_new_fireflies_meetings(
    db: Session, user: SessionUser, client: FirefliesLister
) -> list[FirefliesMeeting]:
    """Recent finished Fireflies meetings that this organization hasn't imported yet."""
    recent = client.list_recent(FIREFLIES_LIST_LIMIT)
    imported = set(
        db.scalars(
            select(Meeting.external_id).where(
                Meeting.org_id == user.org_id,
                Meeting.source == MeetingSource.FIREFLIES.value,
                Meeting.external_id.in_([meeting.fireflies_id for meeting in recent]),
            )
        )
    )
    return [meeting for meeting in recent if meeting.fireflies_id not in imported]


def import_transcript(
    db: Session,
    user: SessionUser,
    *,
    counterpart_id: uuid.UUID,
    source: MeetingSource,
    external_id: str,
    transcript: CommonTranscript,
    reference_notes: ReferenceNotes | None,
) -> ImportResult:
    """Save a meeting with transcript version 1, or return the one already saved.

    Raises NotFound for a counterpart outside the user's organization, and TranscriptRefused
    for a transcript that is too long or not in English. Either way nothing is saved.
    """
    get_counterpart(db, user, counterpart_id)
    existing_id = find_meeting_id(db, user, source, external_id)
    if existing_id is None:
        # The same call from another source: imported from Fireflies, then also uploaded.
        existing_id = _find_by_words(db, user, transcript_fingerprint(transcript))
    if existing_id is not None:
        return ImportResult(existing_id, already_imported=True)
    check_transcript(transcript)

    try:
        meeting = _save(db, user, counterpart_id, source, external_id, transcript, reference_notes)
        db.commit()
    except IntegrityError:
        # Someone saved the same meeting at the same moment: theirs wins, ours is dropped.
        db.rollback()
        existing_id = find_meeting_id(db, user, source, external_id)
        if existing_id is None:
            raise
        return ImportResult(existing_id, already_imported=True)

    logger.info(
        "meeting %s imported from %s: %d segments",
        meeting.id,
        source.value,
        len(transcript.segments),
    )
    return ImportResult(meeting.id, already_imported=False)


def find_meeting_id(
    db: Session, user: SessionUser, source: MeetingSource, external_id: str
) -> uuid.UUID | None:
    return db.scalar(
        select(Meeting.id).where(
            Meeting.org_id == user.org_id,
            Meeting.source == source.value,
            Meeting.external_id == external_id,
        )
    )


def transcript_fingerprint(transcript: CommonTranscript) -> str:
    """SHA-256 of the spoken words only: lowercase, without punctuation, times, speaker names or
    line breaks. A Fireflies transcript and a caption file of it cut lines differently but have
    the same words, so they get the same fingerprint."""
    spoken = " ".join(segment.text for segment in transcript.segments)
    words = re.findall(r"\w+", spoken.lower())
    return hashlib.sha256(" ".join(words).encode()).hexdigest()


def _find_by_words(db: Session, user: SessionUser, content_hash: str) -> uuid.UUID | None:
    return db.scalar(
        select(Meeting.id)
        .where(Meeting.org_id == user.org_id, Meeting.content_hash == content_hash)
        .order_by(Meeting.created_at)
        .limit(1)
    )


def _save(
    db: Session,
    user: SessionUser,
    counterpart_id: uuid.UUID,
    source: MeetingSource,
    external_id: str,
    transcript: CommonTranscript,
    reference_notes: ReferenceNotes | None,
) -> Meeting:
    """Add the meeting and everything below it to the session (not yet committed)."""
    meeting = Meeting(
        org_id=user.org_id,
        counterpart_id=counterpart_id,
        owner_id=user.id,
        title=transcript.title,
        held_at=transcript.held_at,
        state=MeetingState.IMPORTED.value,
        source=source.value,
        external_id=external_id,
        content_hash=transcript_fingerprint(transcript),
    )
    db.add(meeting)
    db.flush()
    db.add_all(
        MeetingParticipant(
            org_id=user.org_id, meeting_id=meeting.id, name=person.name, email=person.email
        )
        for person in transcript.participants
    )
    version = TranscriptVersion(
        org_id=user.org_id,
        meeting_id=meeting.id,
        version_no=1,
        source=source.value,
        created_by=user.id,
        char_count=transcript.char_count(),
    )
    db.add(version)
    db.flush()
    db.add_all(
        TranscriptSegment(
            org_id=user.org_id,
            transcript_version_id=version.id,
            position=position,
            speaker_label=segment.speaker_label,
            start_ms=segment.start_ms,
            end_ms=segment.end_ms,
            text=segment.text,
        )
        for position, segment in enumerate(transcript.segments)
    )
    if reference_notes is not None:
        db.add(
            MeetingReferenceNotes(
                org_id=user.org_id,
                meeting_id=meeting.id,
                overview=reference_notes.overview,
                action_items=reference_notes.action_items,
            )
        )
    db.flush()
    return meeting
