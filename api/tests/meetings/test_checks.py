"""Transcripts that are too long or not in English are refused before anything is saved."""

from datetime import UTC, datetime

import pytest

from app.meetings.checks import MAX_TRANSCRIPT_CHARS, TranscriptRefused, check_transcript
from quorum_contracts.meetings import CommonTranscript, TranscriptSegment

# Synthetic Alpha/Beta speech, the kind of text a real meeting gives.
ENGLISH = (
    "Thanks for joining. We want to agree the onboarding plan for Beta today. "
    "Alpha can start the onboarding in four weeks if the contract is signed by Friday. "
    "That works for us, but we need the training material before the first session. "
    "I will send the draft schedule to you and the team by Monday."
)
SPANISH = (
    "Gracias por venir. Queremos acordar el plan de incorporación para Beta hoy. "
    "Alpha puede empezar la incorporación en cuatro semanas si el contrato se firma el viernes. "
    "Eso nos funciona, pero necesitamos el material de formación antes de la primera sesión."
)
URDU = (
    "آج کی میٹنگ میں شامل ہونے کا شکریہ۔ ہم بیٹا کے لیے آن بورڈنگ کا منصوبہ طے کرنا چاہتے ہیں۔ "
    "الفا چار ہفتوں میں آن بورڈنگ شروع کر سکتا ہے اگر معاہدہ جمعہ تک دستخط ہو جائے۔ "
    "یہ ہمارے لیے ٹھیک ہے لیکن ہمیں پہلے سیشن سے پہلے تربیتی مواد چاہیے۔"
)


def _transcript(*texts: str) -> CommonTranscript:
    segments = [
        TranscriptSegment(
            speaker_label="Speaker 1", start_ms=i * 1000, end_ms=i * 1000 + 900, text=text
        )
        for i, text in enumerate(texts)
    ]
    return CommonTranscript(
        title="Alpha and Beta onboarding call",
        held_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        participants=[],
        segments=segments,
    )


def _english_of_length(length: int) -> str:
    return (ENGLISH * (length // len(ENGLISH) + 1))[:length]


def test_english_transcript_passes() -> None:
    check_transcript(_transcript(ENGLISH))


def test_transcript_at_limit_passes() -> None:
    check_transcript(_transcript(_english_of_length(MAX_TRANSCRIPT_CHARS)))


def test_transcript_over_limit_is_refused() -> None:
    with pytest.raises(TranscriptRefused) as refused:
        check_transcript(_transcript(_english_of_length(MAX_TRANSCRIPT_CHARS + 1)))

    assert refused.value.code == "too_long"
    assert "200,000" in str(refused.value)


@pytest.mark.parametrize("text", [SPANISH, URDU], ids=["spanish", "urdu"])
def test_non_english_transcript_is_flagged(text: str) -> None:
    with pytest.raises(TranscriptRefused) as refused:
        check_transcript(_transcript(text))

    assert refused.value.code == "not_english"
    assert "English" in str(refused.value)


def test_very_short_transcript_is_not_refused() -> None:
    # Too few words to judge the language: letting it through beats refusing a real meeting.
    check_transcript(_transcript("Hola, gracias."))
