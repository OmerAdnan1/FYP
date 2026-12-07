"""What changed inside an edited section besides its words (spec section 6): numbers, dates
and amounts (shown as high importance), replaced pictures, and gaps closed or opened.

All of these read the section's Markdown text only; tables need Pandoc and live in
`quorum_engine.tables`.
"""

import re
from collections import Counter
from dataclasses import dataclass

_NUMBER_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    "fifteen|twenty|thirty|forty|fifty|hundred"
)
_MONTHS = (
    "Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    "Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
_NUMBER = r"\d[\d,]*(?:\.\d+)?"
# One pattern, tried left to right at each place, so "1,200 PKR" is an amount, not a number.
_VALUE = re.compile(
    rf"(?P<amount>(?:PKR|Rs\.?|USD|EUR|GBP|[$€£])\s?{_NUMBER}|{_NUMBER}\s?(?:PKR|USD|EUR|GBP)\b)"
    rf"|(?P<percent>{_NUMBER}\s?%)"
    rf"|(?P<date>\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}\s(?:{_MONTHS})\.?\s\d{{4}}|(?:{_MONTHS})\s\d{{4}})"
    rf"|(?P<duration>\b(?:{_NUMBER}|{_NUMBER_WORDS})[\s-](?:hour|day|week|month|year)s?\b)"
    rf"|(?P<number>\b{_NUMBER}\b)",
    re.IGNORECASE,
)
# Parts of the Markdown that hold ids and file names, not values: {#sec-3c4d5e6f},
# {{< input key >}}, (assets/img-7014de51.png).
_NOT_TEXT = re.compile(r"\{\{<.*?>\}\}|\{[^{}]*\}|\(assets/[^)]*\)")
_PICTURE = re.compile(r"!\[[^\]]*\]\(assets/([A-Za-z0-9][A-Za-z0-9._-]*)\)")
_GAP = re.compile(r'\{\{<\s*gap\s+"((?:[^"\\]|\\.)*)"\s*>\}\}')


@dataclass(frozen=True)
class ValueChange:
    kind: str  # amount, percent, date, duration, number
    before: str | None
    after: str | None


@dataclass(frozen=True)
class PictureChange:
    before: str | None  # the asset name, img-<hash>.<ext>
    after: str | None


def values_changed(before: str, after: str) -> list[ValueChange]:
    """Values that are only in one version, paired in order with others of the same kind."""
    old = _values(before)
    new = _values(after)
    changes = []
    for kind in ("amount", "percent", "date", "duration", "number"):
        removed, added = _only_in_each(
            [text for k, text in old if k == kind], [text for k, text in new if k == kind]
        )
        for index in range(max(len(removed), len(added))):
            changes.append(
                ValueChange(
                    kind,
                    removed[index] if index < len(removed) else None,
                    added[index] if index < len(added) else None,
                )
            )
    return changes


def pictures_changed(before: str, after: str) -> list[PictureChange]:
    """Pictures removed or added; a removed and an added one in the same section are a
    replacement."""
    removed, added = _only_in_each(_PICTURE.findall(before), _PICTURE.findall(after))
    return [
        PictureChange(
            removed[index] if index < len(removed) else None,
            added[index] if index < len(added) else None,
        )
        for index in range(max(len(removed), len(added)))
    ]


def gaps_changed(before: str, after: str) -> tuple[list[str], list[str]]:
    """(gaps closed, gaps opened): the notes of `{{< gap "…" >}}` only in one version."""
    return _only_in_each(_gap_notes(before), _gap_notes(after))


def _gap_notes(text: str) -> list[str]:
    return [note.replace('\\"', '"').replace("\\\\", "\\") for note in _GAP.findall(text)]


def _values(text: str) -> list[tuple[str, str]]:
    plain = _NOT_TEXT.sub(" ", text)
    return [
        (match.lastgroup or "number", " ".join(match.group().split()))
        for match in _VALUE.finditer(plain)
    ]


def _only_in_each(old: list[str], new: list[str]) -> tuple[list[str], list[str]]:
    """Items in `old` but not `new`, and in `new` but not `old`, counting repeats, in order."""
    extra_old = Counter(old) - Counter(new)
    extra_new = Counter(new) - Counter(old)
    return _take(old, extra_old), _take(new, extra_new)


def _take(items: list[str], counts: Counter) -> list[str]:
    taken = []
    for item in items:
        if counts[item] > 0:
            counts[item] -= 1
            taken.append(item)
    return taken
