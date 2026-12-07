"""Compare two versions' sections (spec section 6).

Sections keep their key for their whole life, so the changes are exact:
- added / removed: the key is only in the newer / older `document.qmd`;
- edited: the section file's text differs (renamed too, if its heading changed);
- moved: the section changed place relative to the others. The sections that kept their
  relative order are the longest common subsequence of the two orders; the rest moved.

Word-level highlighting is done by the web app (jsdiff) from the two texts given here.
"""

from dataclasses import dataclass
from typing import Literal

from app.documents import layout
from quorum_engine.sequences import common_pairs

Status = Literal["added", "removed", "edited", "unchanged"]


@dataclass(frozen=True)
class SectionChange:
    key: str
    status: Status
    moved: bool
    renamed: bool
    title_before: str | None
    title_after: str | None
    before: str | None  # the older text; only when the section changed
    after: str | None  # the newer text; only when the section changed


def compare(before_files: dict[str, bytes], after_files: dict[str, bytes]) -> list[SectionChange]:
    """The sections of both versions in the newer order, removed ones where they used to be."""
    before_keys = layout.section_order(before_files[layout.DOCUMENT_FILE])
    after_keys = layout.section_order(after_files[layout.DOCUMENT_FILE])
    kept_in_order = _longest_common_order(before_keys, after_keys)

    changes = []
    for key in _display_order(before_keys, after_keys):
        before = _source(before_files, key) if key in before_keys else None
        after = _source(after_files, key) if key in after_keys else None
        title_before = layout.section_title(before.encode()) if before is not None else None
        title_after = layout.section_title(after.encode()) if after is not None else None
        if before is None:
            status: Status = "added"
        elif after is None:
            status = "removed"
        elif before != after:
            status = "edited"
        else:
            status = "unchanged"
        unchanged = status == "unchanged"
        changes.append(
            SectionChange(
                key=key,
                status=status,
                moved=status in ("edited", "unchanged") and key not in kept_in_order,
                renamed=status == "edited" and title_before != title_after,
                title_before=title_before,
                title_after=title_after,
                before=None if unchanged else before,
                after=None if unchanged else after,
            )
        )
    return changes


def _source(files: dict[str, bytes], key: str) -> str:
    return files.get(layout.section_path(key), b"").decode("utf-8", errors="replace")


def _display_order(before_keys: list[str], after_keys: list[str]) -> list[str]:
    """The newer order, with each removed section placed after the one it used to follow."""
    order = list(after_keys)
    previous: str | None = None
    for key in before_keys:
        if key not in after_keys:
            position = order.index(previous) + 1 if previous is not None else 0
            order.insert(position, key)
        previous = key
    return order


def _longest_common_order(first: list[str], second: list[str]) -> set[str]:
    """The keys of the longest run of sections that appear in the same order in both lists."""
    return {first[i] for i, _ in common_pairs(first, second)}
