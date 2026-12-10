"""Plain-code checks on one written section, before the format check and the claim checker
(plan D5). No model is involved, so these checks hold whatever the prompt says.

The number guard enforces report rule 4: a price, date or quantity found in documents is
"missing input" until a person supplies a current value, so the writer must leave every one
as `{{< input key >}}`. The guard is strict on purpose: any number in prose is a problem,
except in the few places listed in `_ALLOWED`. It cannot see numbers written as words
("four sites"); the claim checker and the reviewer are the backstop for those.

Problem messages go back to the writer for a retry. They may quote its own output, so they
are never logged (rule 8).
"""

import re
from dataclasses import dataclass

from quorum_engine.drafting.types import SectionDraft

# Text where a number is fine. Each match is blanked out before numbers are looked for.
_ALLOWED = [
    re.compile(r"\{\{<\s*input\s+[a-z0-9_]+\s*>\}\}"),  # input keys (gap text is scanned)
    re.compile(r"\{\{<|>\}\}"),  # shortcode brackets
    re.compile(r"\{[#.][^}]*\}"),  # ids and classes: {#sec-a1000004}
    re.compile(r"@(?:sec|fig|tbl|eq)-[A-Za-z0-9_-]+"),  # cross-references
    re.compile(r"\]\([^)]*\)"),  # link and picture targets
    re.compile(r"^[ \t]*\d+[.)][ \t]", re.MULTILINE),  # ordered list markers
    re.compile(r"\bISO(?:/IEC)?[ \t]?\d+(?:-\d+)*(?::\d{4})?"),  # standard names
]
# A number on its own, not part of a word like "P1".
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,:/-]\d+)*")

_CURRENCY_BEFORE = re.compile(r"(?:PKR|Rs\.?|USD|EUR|GBP|\$|€|£)\s*$")
_CURRENCY_AFTER = re.compile(r"^\s*(?:PKR|Rs\b|USD|EUR|GBP|rupees|dollars)", re.IGNORECASE)
_PERCENT_AFTER = re.compile(r"^\s*(?:%|percent\b|per cent\b)", re.IGNORECASE)
_DURATION_AFTER = re.compile(
    r"^\s*(?:working |business |calendar )?(?:minutes?|hours?|days?|weeks?|months?|years?)\b",
    re.IGNORECASE,
)
_MONTHS = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|"
    r"December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)
_MONTH_AFTER = re.compile(rf"^\s*{_MONTHS}\b")
_MONTH_BEFORE = re.compile(rf"\b{_MONTHS}\s*$")
_DATE_SHAPE = re.compile(r"^(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4})$")
_YEAR = re.compile(r"^(?:19|20)\d{2}$")

_INPUT = re.compile(r"\{\{<\s*input\s+([a-z][a-z0-9_]{0,63})\s*>\}\}")
_SHORTCODE = re.compile(r"\{\{<.*?>\}\}")
_RAW_HTML = re.compile(r"</?[A-Za-z][^>]*>")
_TOP_HEADING = re.compile(r"^#{1,2}[ \t]", re.MULTILINE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n")
_MARKUP = re.compile(r"[-*+>|#`_~\s]+")


@dataclass(frozen=True)
class NumberHit:
    text: str
    kind: str  # price, date, time, duration, percentage or quantity


def find_numbers(text: str) -> list[NumberHit]:
    """Every number in the text that is not inside an allowed place, in order."""
    for pattern in _ALLOWED:
        text = pattern.sub(lambda match: " " * len(match.group()), text)
    return [
        NumberHit(match.group(), _kind(match.group(), text[: match.start()], text[match.end() :]))
        for match in _NUMBER.finditer(text)
    ]


def _kind(number: str, before: str, after: str) -> str:
    before, after = before[-12:], after[:30]
    if _DATE_SHAPE.match(number):
        return "date"
    if _CURRENCY_BEFORE.search(before) or _CURRENCY_AFTER.match(after):
        return "price"
    if _PERCENT_AFTER.match(after):
        return "percentage"
    if ":" in number:
        return "time"
    if _DURATION_AFTER.match(after):
        return "duration"
    if _MONTH_AFTER.match(after) or _MONTH_BEFORE.search(before) or _YEAR.match(number):
        return "date"
    return "quantity"


def validate(
    draft: SectionDraft,
    *,
    key: str,
    title: str,
    evidence_ids: set[str],
    allowed_numbers: set[str] | frozenset[str] = frozenset(),
) -> list[str]:
    """Problems with one written section; an empty list means it may go on to the format
    check. `evidence_ids` are the ids this writer was given. `allowed_numbers` are numbers
    the author already wrote in the text a suggestion rewrites (M10 plan S4): they are the
    author's values, not ones copied from documents, so they may stay."""
    markdown = draft.markdown
    # The section's own heading is given, so it is checked for its exact text only: a
    # title from the RFP may hold a digit ("Annex 3"), and no claim may sit in it.
    body = markdown.lstrip().split("\n", 1)[1] if "\n" in markdown.lstrip() else ""
    problems = _heading_problems(markdown, key, title)
    problems += _claim_problems(draft, body, evidence_ids)
    problems += _uncovered_text_problems(draft, body)

    if _RAW_HTML.search(_SHORTCODE.sub("", markdown)):
        problems.append("The section contains raw HTML. Use Markdown only.")

    declared = {slot.key for slot in draft.inputs}
    for used in sorted(set(_INPUT.findall(markdown)) - declared):
        problems.append(f'The input "{used}" is used in the text but not listed in inputs.')

    for hit in find_numbers(body):
        if hit.text in allowed_numbers:
            continue
        problems.append(
            f'"{hit.text}" looks like a {hit.kind}. Write prices, dates and quantities as '
            "{{< input some_key >}} so a person supplies the current value."
        )
    return problems


def _heading_problems(markdown: str, key: str, title: str) -> list[str]:
    expected = f"## {title} {{#sec-{key.removeprefix('s-')}}}"
    first_line = markdown.lstrip().split("\n", 1)[0].strip()
    problems = []
    if first_line != expected:
        problems.append(f'The section must start with the heading "{expected}".')
    if len(_TOP_HEADING.findall(markdown)) > 1:
        problems.append("Use one level-2 heading for the section; use ### for its parts.")
    return problems


def _claim_problems(draft: SectionDraft, body: str, evidence_ids: set[str]) -> list[str]:
    problems = []
    for number, claim in enumerate(draft.claims, start=1):
        if not claim.sentence.strip() or claim.sentence not in body:
            problems.append(
                f"Claim {number}: its sentence was not found word for word in the text."
            )
        elif body.count(claim.sentence) != 1:
            # A gap later replaces the sentence by its text, so it must be unambiguous.
            problems.append(f"Claim {number}: its sentence must appear exactly once.")
        if not claim.evidence_ids:
            problems.append(f"Claim {number} has no evidence ids.")
        for unknown in sorted(set(claim.evidence_ids) - evidence_ids):
            problems.append(
                f'Claim {number} cites "{unknown}", which is not in the evidence given.'
            )
    return problems


def _uncovered_text_problems(draft: SectionDraft, body: str) -> list[str]:
    """Report rule 3 in code: every sentence is a listed claim (so the checker sees it), a
    gap or input (a person supplies it), or a sub-heading. Facts can't slip past unlisted."""
    rest = body
    for claim in draft.claims:
        if claim.sentence.strip():
            rest = rest.replace(claim.sentence, " ")
    problems = []
    for piece in _SENTENCE_END.split(rest):
        if "{{<" in piece or piece.lstrip().startswith("#"):
            continue
        words = _MARKUP.sub(" ", piece).strip()
        if re.search(r"[A-Za-z]{3,}", words):
            problems.append(
                f'"{words[:80]}" is not a listed claim. List every factual sentence as a '
                "claim with its evidence, or write a gap."
            )
    return problems
