"""Find and replace the text a suggestion rewrites (M10 plan, phase 1).

A section file is its heading line, then the body. A suggestion rewrites either a passage
the author selected in the body or the whole body; the heading is never rewritten (it
holds the section id that comments and claims hang on).
"""


class SpliceError(ValueError):
    """The text to rewrite is not a usable part of the section body."""


def _body_start(section: str) -> int:
    newline = section.find("\n")
    return len(section) if newline == -1 else newline + 1


def body_of(section: str) -> str:
    """The section's text below its heading, without outer blank lines."""
    return section[_body_start(section) :].strip()


def find_passage(section: str, start: int, end: int) -> str:
    """The text the author selected (positions in the section file). It must lie in the
    body and hold more than whitespace."""
    if not _body_start(section) <= start < end <= len(section):
        raise SpliceError("The selected text must be inside the section's body.")
    passage = section[start:end]
    if not passage.strip():
        raise SpliceError("The selected text is empty.")
    return passage


def splice(section: str, original: str, proposed: str) -> str:
    """The section with `original` replaced by `proposed`. `original` must appear in the
    body exactly once, so the replacement can't land in the wrong place."""
    start = _body_start(section)
    heading, body = section[:start], section[start:]
    if not original.strip() or body.count(original) != 1:
        raise SpliceError("The text to rewrite must appear exactly once in the section.")
    return heading + body.replace(original, proposed, 1)
