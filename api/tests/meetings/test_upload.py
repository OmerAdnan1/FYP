"""The upload parser: a WebVTT or SRT caption file → the common transcript form."""

from datetime import UTC, datetime

import pytest

from app.config import REPO_ROOT
from app.meetings.checks import TranscriptRefused
from app.meetings.fireflies import FakeFirefliesClient
from app.meetings.upload import parse_captions

UPLOAD_DIR = REPO_ROOT / "seed" / "meetings" / "upload"
HELD_AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)


def _parse(text: str):
    return parse_captions(text.encode(), title="Call", held_at=HELD_AT)


def _refused_code(text: str) -> str:
    with pytest.raises(TranscriptRefused) as refused:
        _parse(text)
    return refused.value.code


@pytest.mark.parametrize("name", ["alpha-beta-onboarding.vtt", "alpha-beta-onboarding.srt"])
def test_upload_gives_same_meeting_as_fireflies_fixture(name: str) -> None:
    from_fireflies = FakeFirefliesClient().get_transcript("ff-alpha-beta-onboarding").transcript

    uploaded = parse_captions((UPLOAD_DIR / name).read_bytes(), title="Onboarding", held_at=HELD_AT)

    assert uploaded.segments == from_fireflies.segments
    assert [p.name for p in uploaded.participants] == [p.name for p in from_fireflies.participants]


def test_title_and_date_come_from_the_caller() -> None:
    transcript = _parse("WEBVTT\n\n00:01.000 --> 00:02.000\nAli: Hello there.\n")

    assert transcript.title == "Call"
    assert transcript.held_at == HELD_AT


def test_reads_teams_voice_tags_and_times_without_hours() -> None:
    text = "WEBVTT\n\nab12-3\n01:02.500 --> 01:04.000\n<v Sara Khan>We agree.</v>\n"

    [segment] = _parse(text).segments

    assert (segment.speaker_label, segment.text) == ("Sara Khan", "We agree.")
    assert (segment.start_ms, segment.end_ms) == (62_500, 64_000)


def test_line_without_a_name_gets_unknown_speaker_and_no_participant() -> None:
    transcript = _parse("1\n00:00:01,000 --> 00:00:02,000\nhello, can you hear me\n")

    assert transcript.segments[0].speaker_label == "Unknown speaker"
    assert transcript.segments[0].text == "hello, can you hear me"
    assert transcript.participants == []


def test_joins_lines_of_one_caption_and_removes_formatting() -> None:
    text = "1\n00:00:01,000 --> 00:00:03,000\nAli: Prices &amp; dates\n<i>later</i>\n"

    assert _parse(text).segments[0].text == "Prices & dates later"


def test_colon_inside_a_sentence_is_not_a_speaker() -> None:
    text = "1\n00:00:01,000 --> 00:00:03,000\nThe plan for next week and the one after: agreed.\n"

    assert _parse(text).segments[0].speaker_label == "Unknown speaker"


def test_skips_notes_header_lines_and_empty_captions() -> None:
    text = (
        "WEBVTT\nKind: captions\n\nNOTE written by hand\n\n"
        "00:00:01.000 --> 00:00:02.000 align:start\n\n"
        "00:00:03.000 --> 00:00:04.000\nAli: Kept.\n"
    )

    assert [s.text for s in _parse(text).segments] == ["Kept."]


def test_windows_line_endings_and_byte_order_mark_are_read() -> None:
    data = "﻿1\r\n00:00:01,000 --> 00:00:02,000\r\nAli: Hi.\r\n".encode()

    assert parse_captions(data, title="Call", held_at=HELD_AT).segments[0].text == "Hi."


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("", "upload_empty"),
        ("WEBVTT\n", "upload_empty"),
        ("Just some notes about the meeting.\n", "upload_not_captions"),
        ("1\n00:00:05,000 --> 00:00:01,000\nAli: Backwards.\n", "upload_bad_time"),
        ("1\n00:00:xx,000 --> 00:00:02,000\nAli: Broken.\n", "upload_bad_time"),
    ],
)
def test_refuses_files_it_cannot_read(text: str, code: str) -> None:
    assert _refused_code(text) == code


def test_refuses_a_file_that_is_not_text() -> None:
    with pytest.raises(TranscriptRefused) as refused:
        parse_captions(b"\xff\xfe\x00\x81binary", title="Call", held_at=HELD_AT)

    assert refused.value.code == "upload_unreadable"


def test_refusal_message_never_quotes_the_file() -> None:
    with pytest.raises(TranscriptRefused) as refused:
        _parse("1\n00:00:05,000 --> 00:00:01,000\nSecret pricing words.\n")

    assert "Secret" not in str(refused.value)
