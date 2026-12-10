"""Uploaded transcript files: WebVTT (.vtt) or SRT (.srt) captions → the common transcript form.

Zoom, Teams and most meeting tools export WebVTT; Fireflies (Pro), Otter and others export SRT.
Both are blocks of "start --> end" plus text, with the speaker as "Name: text" or, in Teams,
"<v Name>text</v>". The file is data only: nothing in it is ever followed (AGENTS.md rule 6).
Refusal messages give a caption number, never the file's words (rule 8).
"""

import hashlib
import html
import re
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.meetings.checks import TranscriptRefused
from app.meetings.fireflies import UNKNOWN_SPEAKER, UNTITLED
from app.meetings.service import ImportResult, import_transcript
from quorum_contracts.meetings import (
    CommonTranscript,
    MeetingSource,
    Participant,
    TranscriptSegment,
)

# 200,000 characters of speech plus the times and numbers around them fits well inside this.
MAX_UPLOAD_BYTES = 1_000_000

# Hours are optional in WebVTT ("01:02.500"); SRT uses a comma before the milliseconds.
_TIME = r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})"
_TIME_LINE = re.compile(rf"^{_TIME}\s*-->\s*{_TIME}")
_TEAMS_SPEAKER = re.compile(r"^<v(?:\.[\w.-]+)?\s+([^>]+)>(.*)$")
_NAMED_SPEAKER = re.compile(r"^([^:<>]{1,60}):\s+(.+)$")
_MAX_NAME_WORDS = 4  # longer text before a colon is a sentence ("The plan for ...: agreed")
# Formatting tags captions may carry (<i>, <b>, <c.yellow>, </v>, <00:00:01.000>).
_TAGS = re.compile(r"</?(?:v|c|i|b|u|lang|ruby|rt)\b[^>]*>|<\d[\d:.]*>")
_SKIPPED_BLOCKS = ("NOTE", "STYLE", "REGION")


def upload_transcript(
    db: Session,
    user: SessionUser,
    *,
    counterpart_id: uuid.UUID,
    filename: str | None,
    data: bytes,
    held_at: datetime,
) -> ImportResult:
    """Parse, check and save an uploaded file. The same file uploaded again is not saved twice."""
    title = Path(filename or "").stem.strip()[:200] or UNTITLED
    transcript = parse_captions(data, title=title, held_at=held_at)
    return import_transcript(
        db,
        user,
        counterpart_id=counterpart_id,
        source=MeetingSource.UPLOAD,
        external_id=hashlib.sha256(data).hexdigest(),
        transcript=transcript,
        reference_notes=None,
    )


def parse_captions(data: bytes, *, title: str, held_at: datetime) -> CommonTranscript:
    """Read a WebVTT or SRT file. Raises TranscriptRefused when it can't be read."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise TranscriptRefused("upload_too_large", "The file is larger than 1 MB.")
    try:
        text = data.decode("utf-8-sig")  # "-sig" drops the byte order mark some tools add
    except UnicodeDecodeError:
        raise TranscriptRefused(
            "upload_unreadable", "The file isn't a text file. Upload a .vtt or .srt file."
        ) from None

    segments = []
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").replace("\r", "\n").strip())
    for number, block in enumerate(blocks, start=1):
        lines = [line.strip() for line in block.split("\n")]
        if _is_skipped(lines[0], number):
            continue
        segment = _segment(lines, number)
        if segment is not None:
            segments.append(segment)

    if not segments:
        raise TranscriptRefused("upload_empty", "The file has no spoken lines.")
    speakers = dict.fromkeys(
        s.speaker_label for s in segments if s.speaker_label != UNKNOWN_SPEAKER
    )
    return CommonTranscript(
        title=title,
        held_at=held_at,
        participants=[Participant(name=name) for name in speakers],
        segments=segments,
    )


def _is_skipped(first_line: str, number: int) -> bool:
    """The WebVTT header block, and comment or style blocks, hold no speech."""
    if not first_line:
        return True  # an empty file
    if number == 1 and first_line.startswith("WEBVTT"):
        return True
    return first_line.split(" ")[0] in _SKIPPED_BLOCKS


def _segment(lines: list[str], number: int) -> TranscriptSegment | None:
    """One caption block → one segment, or None when it has no words."""
    # The time line is first, or second after a caption number or id.
    time_index = next((i for i, line in enumerate(lines[:2]) if "-->" in line), None)
    if time_index is None:
        raise TranscriptRefused(
            "upload_not_captions",
            f"Caption {number} has no start --> end time. Upload a .vtt or .srt file.",
        )
    start_ms, end_ms = _times(lines[time_index], number)
    words = " ".join(line for line in lines[time_index + 1 :] if line)
    speaker, said = _speaker(words)
    said = html.unescape(_TAGS.sub("", said)).strip()
    if not said:
        return None
    return TranscriptSegment(speaker_label=speaker, start_ms=start_ms, end_ms=end_ms, text=said)


def _times(line: str, number: int) -> tuple[int, int]:
    match = _TIME_LINE.match(line)
    if match is None:
        raise TranscriptRefused(
            "upload_bad_time", f"Caption {number} has a time Quorum can't read."
        )
    start_ms = _to_ms(*match.groups()[:4])
    end_ms = _to_ms(*match.groups()[4:])
    if end_ms < start_ms:
        raise TranscriptRefused("upload_bad_time", f"Caption {number} ends before it starts.")
    return start_ms, end_ms


def _to_ms(hours: str | None, minutes: str, seconds: str, millis: str) -> int:
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis)


def _speaker(words: str) -> tuple[str, str]:
    """Split "Name: text" or "<v Name>text" into (speaker, text)."""
    for pattern in (_TEAMS_SPEAKER, _NAMED_SPEAKER):
        match = pattern.match(words)
        if match and len(match.group(1).split()) <= _MAX_NAME_WORDS:
            return match.group(1).strip(), match.group(2)
    return UNKNOWN_SPEAKER, words
