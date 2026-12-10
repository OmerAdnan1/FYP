"""Meetings and the common transcript form.

Every meeting source (Fireflies, an uploaded file, later a room recording) is turned into a
`CommonTranscript` first, so everything after that point is built once (Meeting module plan).
Transcript text is data, never instructions (AGENTS.md rule 6).
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from quorum_contracts.counterparts import Counterpart

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Milliseconds = Annotated[int, Field(ge=0)]


class MeetingState(StrEnum):
    """The life of a meeting record (module plan, section "Life of a meeting record")."""

    IMPORTED = "imported"
    TRANSCRIPT_CHECKED = "transcript_checked"
    EXTRACTED = "extracted"
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class MeetingSource(StrEnum):
    FIREFLIES = "fireflies"
    UPLOAD = "upload"


class Participant(BaseModel):
    """Someone who took part, as the source names them. Matched to people in Phase 2."""

    name: NonBlank
    email: str | None = None


class TranscriptSegment(BaseModel):
    """One speaker turn: who spoke, when, and what was said."""

    speaker_label: NonBlank
    start_ms: Milliseconds
    end_ms: Milliseconds
    text: NonBlank

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> Self:
        if self.end_ms < self.start_ms:
            raise ValueError("a segment cannot end before it starts")
        return self


class CommonTranscript(BaseModel):
    """The one form every meeting source is converted into before it is saved."""

    title: NonBlank
    held_at: datetime
    participants: list[Participant]
    segments: Annotated[list[TranscriptSegment], Field(min_length=1)]

    def char_count(self) -> int:
        """Characters of spoken text, checked against the 200,000 limit (NFR Input limits)."""
        return sum(len(segment.text) for segment in self.segments)


class FirefliesMeeting(BaseModel):
    """A finished Fireflies meeting not yet imported, shown in the "Sync now" list."""

    fireflies_id: str
    title: str
    held_at: datetime
    participants: list[str]  # as Fireflies lists them (usually emails)


class MeetingImportRequest(BaseModel):
    """The Import button on the Sync now list: which Fireflies meeting, and its counterpart."""

    fireflies_id: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    counterpart_id: uuid.UUID


class MeetingImported(BaseModel):
    """The answer to an upload: the meeting, and whether this file was uploaded before."""

    meeting_id: uuid.UUID
    already_imported: bool


class MeetingSummary(BaseModel):
    """One row of the Meetings list."""

    id: uuid.UUID
    title: str
    held_at: datetime
    counterpart: Counterpart
    source: MeetingSource
    state: MeetingState
    created_at: datetime


class MeetingDetail(MeetingSummary):
    """One meeting with its current transcript version."""

    participants: list[Participant]
    transcript_version_no: int
    segments: list[TranscriptSegment]
    # Fireflies' own notes: reference only, never outcomes or evidence (module plan).
    reference_overview: str | None
    reference_action_items: list[str]
