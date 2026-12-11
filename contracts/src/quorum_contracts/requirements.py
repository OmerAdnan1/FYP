"""What M6 (RFP requirements) hands to the API, the web screen and M7 (M6 plan, "Contracts").

Field names are the web's requirement types (`web/lib/projects/types.ts`) in snake_case;
the web maps them. Every value taken from the RFP is a quote with a source, so a person can
check it, and nothing here is ever followed as an instruction (rule 6).
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Kind = Literal["content", "submission", "evaluation"]
Priority = Literal["must", "should", "may"]
Origin = Literal["extracted", "split", "edited", "added"]
Basis = Literal["explicit", "inferred"]


class RequirementSource(BaseModel):
    """Where a value is in the RFP. A DOCX has no pages: `page` is None and `location` is
    the heading path and paragraph."""

    page: int | None
    clause: str
    location: str  # display text: "p. 4", or "3 Scope > para 12"
    quote: str  # the RFP's own text at that place
    bbox: list[float] | None = None  # [x0, y0, x1, y1] on `page`, PDFs only
    exact: bool = True  # False: the model's quote only nearly matched (item is unclear)


class Requirement(BaseModel):
    id: str
    clause: str  # "4.2(b)"; a split part gets "4.2(b)-1"
    text: str  # extracted: the RFP's words; edited or added: a person's words
    kind: Kind
    # None for evaluation rules. For content, None means the RFP states no strength: it is
    # unclear, never treated as optional.
    priority: Priority | None
    group_id: str | None  # None for submission and evaluation rules
    origin: Origin
    split_from: str | None = None  # the id of the requirement this part came from
    unclear: str | None = None  # why it needs a person's look
    basis: Basis = "explicit"  # inferred: implied by the quoted sentence, not stated
    condition: str | None = None  # quoted, e.g. "if hosting is on-premises"
    prohibition: bool = False  # "must not…": the negation is kept, never dropped
    kept_as_is: bool = False  # a person looked at an unclear one and kept it
    not_applicable: str | None = None  # the person's reason
    source: RequirementSource | None
    created_by: str | None  # a user id; None when the model proposed it

    @field_validator("not_applicable")
    @classmethod
    def reason_has_text(cls, reason: str | None) -> str | None:
        if reason is not None and not reason.strip():
            raise ValueError("say why it does not apply")
        return reason.strip() if reason else reason

    @model_validator(mode="after")
    def origin_rules(self) -> "Requirement":
        if self.origin == "extracted" and self.source is None:
            raise ValueError("an extracted requirement points to its place in the RFP")
        if self.origin == "added" and self.source is not None:
            raise ValueError("a requirement a person added has no RFP source")
        if self.origin == "split" and not self.split_from:
            raise ValueError("a split part names the requirement it came from")
        if self.basis == "inferred" and not self.unclear:
            raise ValueError("an inferred requirement is unclear until a person keeps it")
        return self


class RequirementGroup(BaseModel):
    id: str
    name: str
    order: int


class ExcerptLine(BaseModel):
    label: str  # the clause or row label, e.g. "(b)"
    text: str


class RfpExcerpt(BaseModel):
    """The RFP text around a clause, for the side panel. Data, never instructions."""

    page: int | None
    clause: str
    heading: str
    lines: list[ExcerptLine]


class SkippedSection(BaseModel):
    section_id: str  # "S3": what the author names to force it in
    clause: str
    heading: str
    page: int | None
    reason: str


class Coverage(BaseModel):
    """How many text blocks ended in each state (the coverage ledger, plan D10)."""

    processed: int = 0
    no_requirement: int = 0
    skipped_boilerplate: int = 0
    unreadable: int = 0
    failed: int = 0
    ocr_pages: int = 0  # pages read from an image by the model (scanned PDFs)

    @property
    def complete(self) -> bool:
        """True only when every block was read: never claim more than was done."""
        return self.unreadable == 0 and self.failed == 0


class ExtractionNotes(BaseModel):
    ignored_instruction_lines: int = 0  # instruction-like or hidden lines removed (rule 6)
    rejected_quotes: int = 0  # model quotes not found in the RFP
    net_checked: int = 0  # sentences the keyword net asked the model about
    net_added: int = 0  # requirements the net found that extraction missed
    skipped_sections: list[SkippedSection] = []
    coverage: Coverage = Coverage()
    model: str
    prompt_version: str


class ResponseSection(BaseModel):
    """One part of the document the RFP tells bidders to submit."""

    id: str
    order: int
    parent_id: str | None = None  # nested headings ("Volume 1" > "1.2 Methodology")
    document_role: str | None = None  # "technical", "financial" for separate documents
    basis: Literal["explicit", "proposed"]  # explicit: the RFP prescribes it
    title: str
    kind: Literal["section", "form", "annex", "artifact"]  # artifact: e.g. a compliance matrix
    heading_locked: bool = False  # true only when the RFP says to keep its headings
    order_locked: bool = False
    required_fields: list[str] = []  # for artifacts, e.g. ["Requirement", "Compliance"]
    instructions: str | None = None  # what the RFP says goes in it (a quote)
    page_limit: int | None = None
    group_ids: list[str] = []  # requirement groups answered in this section
    source: RequirementSource | None = None
    origin: Origin


class SubmissionRule(BaseModel):
    id: str
    topic: Literal[
        "format",
        "font",
        "page_limit",
        "file",
        "copies",
        "language",
        "delivery",
        "signature",
        "other",
    ]
    text: str
    source: RequirementSource | None
    origin: Origin


class TenderMetadata(BaseModel):
    """Each value is a quote from the RFP; nothing is guessed. The project's deadline is
    still entered by a person (rule 4)."""

    reference: str | None = None
    authority: str | None = None
    title: str | None = None
    contacts: list[str] = []
    deadline_text: str | None = None
    sources: list[RequirementSource] = []


class ResponseStructure(BaseModel):
    sections: list[ResponseSection] = Field(default_factory=list)  # empty: none prescribed
    rules: list[SubmissionRule] = Field(default_factory=list)

    @model_validator(mode="after")
    def sections_form_a_tree(self) -> "ResponseStructure":
        ids = [section.id for section in self.sections]
        if len(ids) != len(set(ids)):
            raise ValueError("response section ids are unique")
        for section in self.sections:
            if section.parent_id is not None and section.parent_id not in ids:
                raise ValueError("a response section's parent is in the structure")
        return self
