"""Outlines: which sections a generated document has, in which order (plan D1, D2).

An outline is a file `templates/_outlines/<name>/v<N>/outline.json`, referred to as
`<name>@v<N>`, versioned like templates. It holds structure only; the look is the template.

    {
      "name": "Alpha tender response",
      "organization_id": "…" or null,        # null: any organization may use it
      "document_types": ["tender_response"],
      "sections": [
        {"title": "Cover letter", "guidance": "…"},
        {"from_requirements": true, "guidance": "…"},   # one section per requirement group
        {"title": "Team", "guidance": "…"}
      ]
    }
"""

import re
import secrets
import uuid
from pathlib import Path

from pydantic import BaseModel, ValidationError, model_validator

from quorum_contracts.requirements import ResponseStructure
from quorum_engine.drafting.types import OutlineSection, Requirement

OUTLINE_FILE = "outline.json"
_TITLE_MARKUP = re.compile(r"\{[^}]*\}|<[^>]*>|[{}<>`\[\]#*_|\\]")
_REF_PATTERN = re.compile(r"([a-z][a-z0-9-]{0,40})@v([1-9][0-9]{0,3})")


class OutlineNotFound(Exception):
    """The reference is malformed, the file is invalid, or no outline fits."""


class NoRequirements(Exception):
    """The outline answers requirements, but none are applicable (failure code
    `no_requirements`)."""


class OutlineEntry(BaseModel):
    title: str | None = None
    from_requirements: bool = False
    guidance: str

    @model_validator(mode="after")
    def fixed_sections_need_a_title(self) -> "OutlineEntry":
        if not self.from_requirements and not self.title:
            raise ValueError("a fixed section needs a title")
        return self


class Outline(BaseModel):
    ref: str = ""
    organization_id: uuid.UUID | None
    document_types: list[str]
    sections: list[OutlineEntry]

    @model_validator(mode="after")
    def at_most_one_requirement_slot(self) -> "Outline":
        if sum(entry.from_requirements for entry in self.sections) > 1:
            raise ValueError("an outline has at most one from_requirements slot")
        return self


def load_outline(outlines_dir: Path, ref: str) -> Outline:
    match = _REF_PATTERN.fullmatch(ref)
    if match is None:
        raise OutlineNotFound(ref)
    name, number = match.groups()
    path = outlines_dir / name / f"v{number}" / OUTLINE_FILE
    try:
        outline = Outline.model_validate_json(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValidationError) as error:
        raise OutlineNotFound(ref) from error
    return outline.model_copy(update={"ref": ref})


def pick_outline(outlines_dir: Path, org_id: uuid.UUID, document_type: str) -> Outline:
    """The newest outline the organization owns for this document type, else the newest
    shared one (organization_id null). Never another organization's outline."""
    best: tuple[int, int, Outline] | None = None  # (own?, version, outline)
    for path in sorted(outlines_dir.glob(f"*/v*/{OUTLINE_FILE}")):
        ref = f"{path.parent.parent.name}@{path.parent.name}"
        try:
            outline = load_outline(outlines_dir, ref)
        except OutlineNotFound:
            continue
        if outline.organization_id not in (None, org_id):
            continue
        if document_type not in outline.document_types:
            continue
        rank = (int(outline.organization_id == org_id), int(path.parent.name[1:]))
        if best is None or rank > best[:2]:
            best = (*rank, outline)
    if best is None:
        raise OutlineNotFound(f"{document_type} for this organization")
    return best[2]


def build_outline(
    outline: Outline,
    requirements: list[Requirement],
    *,
    response: ResponseStructure | None = None,
    group_members: dict | None = None,
) -> tuple[list[OutlineSection], int]:
    """The document's sections, and how many requirements were skipped as not applicable.

    The requirement slot becomes one section per drafting group, in the order the groups
    first appear in the RFP. Groups with only not-applicable requirements get no section.
    """
    applicable = [r for r in requirements if not r.not_applicable]
    skipped = len(requirements) - len(applicable)
    has_slot = any(entry.from_requirements for entry in outline.sections)
    if has_slot and not applicable:
        raise NoRequirements()

    keys = _KeyMaker()
    sections: list[OutlineSection] = []
    prescribed = sorted(response.sections, key=lambda s: s.order) if response else []
    locked = any(s.order_locked for s in prescribed)
    for entry in outline.sections:
        if entry.from_requirements and prescribed:
            for part in prescribed:
                ids = [
                    rid for group in part.group_ids for rid in (group_members or {}).get(group, [])
                ]
                sections.append(
                    OutlineSection(
                        key=keys.new(),
                        title=_safe_title(part.title),
                        guidance=entry.guidance,
                        rfp_instructions=part.instructions,
                        requirement_ids=ids,
                    )
                )
        elif entry.from_requirements:
            sections += _group_sections(applicable, entry.guidance, keys)
        elif not locked:
            sections.append(
                OutlineSection(key=keys.new(), title=entry.title or "", guidance=entry.guidance)
            )
    return sections, skipped


def _group_sections(
    requirements: list[Requirement], guidance: str, keys: "_KeyMaker"
) -> list[OutlineSection]:
    groups: dict[str, list[str]] = {}  # dicts keep insertion order: RFP order
    for requirement in requirements:
        groups.setdefault(requirement.group, []).append(requirement.id)
    return [
        OutlineSection(
            key=keys.new(), title=_safe_title(group), guidance=guidance, requirement_ids=ids
        )
        for group, ids in groups.items()
    ]


def _safe_title(group: str) -> str:
    """A group name comes from the RFP (document text, rule 6). It becomes a heading and is
    put in the prompt as the heading to copy, so keep it one short line with no markup."""
    plain = " ".join(_TITLE_MARKUP.sub(" ", group).split())
    return plain[:80].rstrip() or "Requirements"


class _KeyMaker:
    """Section keys `s-` + 8 random hex digits, never the same twice in one document."""

    def __init__(self) -> None:
        self.used: set[str] = set()

    def new(self) -> str:
        key = f"s-{secrets.token_hex(4)}"
        while key in self.used:
            key = f"s-{secrets.token_hex(4)}"
        self.used.add(key)
        return key
