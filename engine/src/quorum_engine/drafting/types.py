"""Data shapes for the AI section writer (M7), plan section 3.

They live here until the team approves moving them to `contracts/` (plan, "Changes during
build"). The engine takes and returns these plain values: it never touches the database,
Git or the API.
"""

from typing import Literal

from pydantic import BaseModel, Field

ClaimState = Literal["supported", "partial", "conflict", "gap"]
CoverageState = Literal[
    "supported", "partial", "conflict", "gap", "missing_input", "not_applicable"
]

INPUT_KEY_PATTERN = r"^[a-z][a-z0-9_]{0,63}$"


class Requirement(BaseModel):
    """One requirement from the RFP, as corrected by a person in M6 (assumed shape)."""

    id: str
    text: str
    group: str  # M6 drafting group, e.g. "Service desk"; one section per group
    not_applicable: bool = False


class Evidence(BaseModel):
    """One passage of company evidence, mapped from Memory (plan section 3 table)."""

    evidence_id: str
    source_title: str
    location: str  # e.g. "p. 3"
    quote: str


class OutlineSection(BaseModel):
    key: str  # s-xxxxxxxx
    title: str
    guidance: str
    rfp_instructions: str | None = None
    requirement_ids: list[str] = []  # empty for fixed sections


class DraftClaim(BaseModel):
    sentence: str
    evidence_ids: list[str]


class InputSlot(BaseModel):
    key: str = Field(pattern=INPUT_KEY_PATTERN)
    label: str


class SectionDraft(BaseModel):
    """What the writer returns for one section (structured output, D4)."""

    markdown: str
    claims: list[DraftClaim] = []
    gaps: list[str] = []
    inputs: list[InputSlot] = []
