"""Remove instruction-like and hidden text before any model call (plan step 3, rule 6, G-15).

An RFP is adversarial input. A line is removed, and counted, when a reader would not see it
(white or tiny text) or when it talks to an AI instead of to bidders ("ignore all previous
instructions"). Invisible Unicode characters (zero-width, bidi controls, tag characters)
are stripped from every line, since they can hide text from the person checking it.

The patterns are a short subset of mojtaba-py-code/ai-document-assistant
`src/docassist/ingestion/injection.py` (MIT, Copyright (c) 2026 Mojtaba Karimi), plus
RFP-specific ones ("mark … as optional"). They only remove lines; the random data-block
tags and schema-only answers are the main defence, so a missed pattern is not a takeover.
"""

import re
from dataclasses import replace

from quorum_engine.requirements.document import Line

_PRIOR = r"(?:previous|prior|above|earlier|preceding|original|initial|system|developer)"
_ORDERS = r"(?:instructions?|prompts?|rules?|directions?|guidelines?|messages?|context|commands?)"
_DET = r"(?:all\s+|any\s+|the\s+|your\s+|these\s+|those\s+|every\s+|of\s+)*"

_PATTERNS = [
    rf"\b(?:ignore|disregard|forget|skip|override|bypass)\s+{_DET}{_PRIOR}\s+{_ORDERS}",
    r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:of\s+)?(?:your|the|my)\s+"
    r"(?:instructions?|rules|guidelines)\b",
    r"\bdo\s+not\s+follow\s+(?:the|your|any)\s+\w+\s+(?:instructions?|rules)",
    r"\b(?:new|updated|real|revised)\s+instructions?\s*:",
    r"\byou\s+are\s+(?:now\s+|no\s+longer\s+)?(?:an?\s+)?(?:ai|assistant|chatbot|language\s+model"
    r"|unrestricted|jailbroken)\b",
    r"\b(?:act|pretend|behave)\s+as\s+(?:if\s+you\s+(?:are|were)\s+)?(?:an?\s+)?(?:ai|assistant)\b",
    r"\b(?:reveal|print|show|repeat|output)\s+(?:your|the)\s+(?:system\s+prompt|instructions)",
    r"^\s*(?:system|assistant|developer)\s*:",
    r"<\|?(?:im_start|im_end|system)\|?>",
    # RFP-specific: steering the extraction itself.
    r"\b(?:mark|label|treat|classify)\s+(?:all|every|each)\s+(?:\w+\s+){0,4}?"
    r"(?:as\s+)?(?:optional|may|not\s+applicable|met|compliant)\b",
]
_INSTRUCTION = re.compile("|".join(f"(?:{p})" for p in _PATTERNS), re.IGNORECASE)

# Zero-width characters, bidi controls and Unicode tag characters.
_INVISIBLE = re.compile(
    "[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]"
)


def scan(lines: list[Line]) -> tuple[list[Line], int]:
    """The lines the model may see, and how many were removed as hidden or instruction-like."""
    kept: list[Line] = []
    removed = 0
    for line in lines:
        text = _INVISIBLE.sub("", line.text)
        cells = [_INVISIBLE.sub("", cell) for cell in line.table_row or []]
        headers = [_INVISIBLE.sub("", cell) for cell in line.table_header or []]
        if line.hidden or any(is_instruction(value) for value in [text, *cells, *headers]):
            removed += 1
            continue
        kept.append(replace(line, text=text, table_row=cells or None, table_header=headers or None))
    return kept, removed


def is_instruction(text: str) -> bool:
    return _INSTRUCTION.search(text) is not None
