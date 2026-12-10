"""The common transcript form refuses data that later phases could not trust."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from quorum_contracts.meetings import CommonTranscript, Participant, TranscriptSegment

HELD_AT = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _segment(**changes: object) -> TranscriptSegment:
    fields = {"speaker_label": "Speaker 1", "start_ms": 0, "end_ms": 1500, "text": "Hello."}
    fields.update(changes)
    return TranscriptSegment(**fields)


def test_common_transcript_accepts_a_valid_transcript() -> None:
    transcript = CommonTranscript(
        title="Alpha and Beta onboarding call",
        held_at=HELD_AT,
        participants=[Participant(name="Speaker 1", email=None)],
        segments=[_segment(), _segment(start_ms=1500, end_ms=3000, text="Four weeks.")],
    )

    assert len(transcript.segments) == 2
    assert transcript.char_count() == len("Hello.") + len("Four weeks.")


def test_common_transcript_rejects_segment_ending_before_it_starts() -> None:
    with pytest.raises(ValidationError):
        _segment(start_ms=2000, end_ms=1000)


def test_segment_times_cannot_be_negative() -> None:
    with pytest.raises(ValidationError):
        _segment(start_ms=-1)


@pytest.mark.parametrize("field", ["speaker_label", "text"])
def test_segment_speaker_and_text_cannot_be_blank(field: str) -> None:
    with pytest.raises(ValidationError):
        _segment(**{field: "   "})


def test_common_transcript_needs_at_least_one_segment() -> None:
    with pytest.raises(ValidationError):
        CommonTranscript(title="Empty call", held_at=HELD_AT, participants=[], segments=[])
