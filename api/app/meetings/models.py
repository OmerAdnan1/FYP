"""Meeting tables (Table 4.23): a meeting, who took part, its transcript versions and segments.

Every table carries org_id with an index that starts with it (AGENTS.md rule 1). A transcript
version is written once and never updated; a correction adds a new version (rule 2).
Deleting a meeting deletes everything below it.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from quorum_contracts.meetings import MeetingSource, MeetingState


def _one_of(column: str, values: list[str]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} in ({quoted})"


MEETING_STATES = [state.value for state in MeetingState]
MEETING_SOURCES = [source.value for source in MeetingSource]
TRANSCRIPT_SOURCES = [*MEETING_SOURCES, "correction"]


class Meeting(Base):
    __tablename__ = "meetings"
    __table_args__ = (
        # A Fireflies meeting or uploaded file is saved once per organization (Sec 5.7.2).
        UniqueConstraint(
            "org_id", "source", "external_id", name="uq_meetings_org_id_source_external_id"
        ),
        CheckConstraint(_one_of("state", MEETING_STATES), name="meetings_state_valid"),
        CheckConstraint(_one_of("source", MEETING_SOURCES), name="meetings_source_valid"),
        # Finds the same call arriving from another source (Fireflies, then an upload).
        Index("ix_meetings_org_id_content_hash", "org_id", "content_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    counterpart_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("counterparts.id"))  # FR-11
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(500))
    held_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(30))
    source: Mapped[str] = mapped_column(String(20))
    external_id: Mapped[str] = mapped_column(String(200))  # Fireflies id, or the file's SHA-256
    content_hash: Mapped[str] = mapped_column(String(64))  # SHA-256 of the spoken words only
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MeetingParticipant(Base):
    """Someone who took part, as the source names them. Matched to people in Phase 2."""

    __tablename__ = "meeting_participants"
    __table_args__ = (Index("ix_meeting_participants_org_id_meeting_id", "org_id", "meeting_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))  # empty: external
    side: Mapped[str | None] = mapped_column(String(20))  # set when matched (Phase 2)


class TranscriptVersion(Base):
    """One version of a meeting's transcript. Never updated: a correction adds a new version."""

    __tablename__ = "transcript_versions"
    __table_args__ = (
        UniqueConstraint("meeting_id", "version_no", name="uq_transcript_versions_meeting_version"),
        Index("ix_transcript_versions_org_id_meeting_id", "org_id", "meeting_id"),
        CheckConstraint(
            _one_of("source", TRANSCRIPT_SOURCES), name="transcript_versions_source_valid"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    meeting_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    version_no: Mapped[int] = mapped_column(Integer)
    based_on_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transcript_versions.id"))
    source: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    char_count: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TranscriptSegment(Base):
    """One speaker turn of a transcript version. Outcomes link to these in Phase 3."""

    __tablename__ = "transcript_segments"
    __table_args__ = (
        UniqueConstraint(
            "transcript_version_id", "position", name="uq_transcript_segments_version_position"
        ),
        Index("ix_transcript_segments_org_id_version_id", "org_id", "transcript_version_id"),
        CheckConstraint("start_ms >= 0 and end_ms >= start_ms", name="transcript_segments_times"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    transcript_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcript_versions.id", ondelete="CASCADE")
    )
    position: Mapped[int] = mapped_column(Integer)  # 0, 1, 2… in speaking order
    speaker_label: Mapped[str] = mapped_column(String(200))
    start_ms: Mapped[int] = mapped_column(Integer)
    end_ms: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)


class MeetingReferenceNotes(Base):
    """Fireflies' own summary and action items. Reference only: never outcomes or evidence."""

    __tablename__ = "meeting_reference_notes"
    __table_args__ = (
        Index("ix_meeting_reference_notes_org_id_meeting_id", "org_id", "meeting_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), unique=True
    )
    overview: Mapped[str | None] = mapped_column(Text)
    action_items: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
