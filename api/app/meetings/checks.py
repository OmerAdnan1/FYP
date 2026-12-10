"""Checks a transcript passes before it is saved: length limit and English only.

Report: NFR Input limits (200,000 characters), NFR Language support, A9 and UC-10 E4
(other languages are flagged and not processed). Messages never quote the transcript (rule 8).
"""

import re

from quorum_contracts.meetings import CommonTranscript

MAX_TRANSCRIPT_CHARS = 200_000

# Below this many words there is too little text to judge the language, so we let it through:
# wrongly refusing a real meeting is worse than processing a two-line one.
MIN_WORDS_TO_JUDGE = 20

# English speech is roughly 40-50% of these words; other languages score far lower.
ENGLISH_SHARE_NEEDED = 0.25

COMMON_ENGLISH_WORDS = frozenset(
    """
    a about after all also an and any are as at be because been before but by can could
    did do does for from get go going had has have he her here him his how i if in into
    is it its just know let like me more my need no not now of on one or our out so some
    that the their them then there they this to up us very was we well were what when
    which who will with would yes you your
    """.split()
)


class TranscriptRefused(Exception):
    """A transcript Quorum must not process. `code` is short and safe to store or log."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def check_transcript(transcript: CommonTranscript) -> None:
    """Raise TranscriptRefused if the transcript is too long or not in English."""
    char_count = transcript.char_count()
    if char_count > MAX_TRANSCRIPT_CHARS:
        raise TranscriptRefused(
            "too_long",
            f"The transcript has {char_count:,} characters; the limit is {MAX_TRANSCRIPT_CHARS:,}.",
        )
    text = " ".join(segment.text for segment in transcript.segments)
    if not looks_english(text):
        raise TranscriptRefused(
            "not_english", "Not processed: Quorum handles meetings in English only."
        )


def looks_english(text: str) -> bool:
    """True if enough words are everyday English words, or the text is too short to judge."""
    words = re.findall(r"\w+", text.lower())
    if len(words) < MIN_WORDS_TO_JUDGE:
        return True
    common = sum(1 for word in words if word in COMMON_ENGLISH_WORDS)
    return common / len(words) >= ENGLISH_SHARE_NEEDED
