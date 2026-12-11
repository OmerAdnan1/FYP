"""Read an RFP and turn it into verified requirements (M6 plan, "Components").

read → injection scan → segment → triage → extract each kept section → verify every quote
→ split compound items → recall net (`coverage.py`) → merge duplicates → flag conflicts.
Every block ends in the coverage ledger with what happened to it, so the screen never claims
a block was read when it was skipped or its model call failed (plan D10).
"""

import re
from dataclasses import dataclass, replace
from pathlib import Path
from secrets import token_hex

from pydantic import BaseModel

from quorum_contracts.requirements import (
    ExtractionNotes,
    Requirement,
    RequirementGroup,
    ResponseStructure,
    SkippedSection,
    TenderMetadata,
)
from quorum_engine.llm import LLM, ModelRefused, VisionLLM
from quorum_engine.requirements import consolidate, coverage, grouping, structure
from quorum_engine.requirements import extract as extract_step
from quorum_engine.requirements import split as split_step
from quorum_engine.requirements import triage as triage_step
from quorum_engine.requirements.document import Block, Section
from quorum_engine.requirements.injection import scan
from quorum_engine.requirements.read import read_rfp
from quorum_engine.requirements.segment import segment
from quorum_engine.requirements.verify import verify

_DEFINITIONS_HEADING = re.compile(r"\bdefinitions\b", re.IGNORECASE)
# '"Service Desk" means …', with straight or curly quotes (rendered RFPs use curly ones).
_DEFINED_TERM = re.compile(r"[\"'“”‘’]([^\"'“”‘’]+)[\"'“”‘’]\s+(?:means|refers to|is)\b", re.I)

PROMPT_VERSION = (
    f"{extract_step.PROMPT_VERSION[:12]}-{triage_step.PROMPT_VERSION}"
    f"-{grouping.PROMPT_VERSION}-{structure.PROMPT_VERSION}-{split_step.PROMPT_VERSION}"
    f"-{consolidate.PROMPT_VERSION}-{coverage.PROMPT_VERSION}"
)


@dataclass(frozen=True)
class LedgerEntry:
    """What happened to one block. Ids and states only, never text (rule 8)."""

    section: str
    block_index: int
    page: int | None
    clause: str
    disposition: str  # processed, no_requirement, skipped_boilerplate, failed


class Extraction(BaseModel):
    requirements: list[Requirement]
    notes: ExtractionNotes
    ledger: list[LedgerEntry]
    structure: ResponseStructure = ResponseStructure()
    metadata: TenderMetadata = TenderMetadata()
    groups: list[RequirementGroup] = []
    # What each recall layer added, for the eval (plan step 8). Requirements from the first
    # extraction = len(requirements) - count_check_added - notes.net_added.
    rechecked_sections: list[str] = []  # section ids the count check read a second time
    count_check_added: int = 0  # requirements found by that second read


def extract_requirements(
    data: bytes,
    llm: LLM,
    *,
    model: str,
    only: set[str] | None = None,
    pandoc: Path | None = None,
    vision: VisionLLM | None = None,
) -> Extraction:
    """The whole RFP (PDF or DOCX), or with `only` just those section ids, extracted with no
    triage (an author forcing a skipped section in). The keyword net runs in both cases; the
    count check needs triage labels, so it does not run with `only`. `pandoc` is the
    configured Pandoc path, used for a DOCX; `vision` reads the pages of a scanned PDF."""
    read = read_rfp(data, pandoc=pandoc, vision=vision)
    lines, ignored = scan(read)
    sections = segment(lines)
    notes = ExtractionNotes(
        model=model, prompt_version=PROMPT_VERSION, ignored_instruction_lines=ignored
    )
    notes.coverage.ocr_pages = len({line.page for line in read if line.ocr})
    definition_ids = {s.id for s in sections if _DEFINITIONS_HEADING.search(s.heading)}
    definitions = _definitions([s for s in sections if s.id in definition_ids])
    labels = (
        {} if only is not None else triage_step.triage(_triageable(sections, definition_ids), llm)
    )

    requirements, ledger, rechecked, count_check_added = _collect_requirements(
        sections, only, definition_ids, definitions, labels, notes, llm
    )
    outline, meta = ResponseStructure(), TenderMetadata()
    groups = []
    if only is None:
        outline, rejected = structure.extract_structure(sections, labels, llm)
        meta, rejected_meta = structure.extract_metadata(sections, llm)
        notes.rejected_quotes += rejected + rejected_meta
        groups = grouping.assign(requirements, outline, llm)
    return Extraction(
        groups=groups,
        structure=outline,
        metadata=meta,
        requirements=requirements,
        notes=notes,
        ledger=ledger,
        rechecked_sections=rechecked,
        count_check_added=count_check_added,
    )


def _collect_requirements(sections, only, definition_ids, definitions, labels, notes, llm):
    requirements: list[Requirement] = []
    ledger: list[LedgerEntry] = []
    read: list[Section] = []  # extracted without a failure: the keyword net checks these
    rechecked: list[str] = []
    count_check_added = 0
    for section in sections:
        if only is not None and section.id not in only:
            continue
        if section.id in definition_ids:
            ledger += _entries(section, "no_requirement")  # context only, never extracted
            continue
        if only is None and triage_step.is_skipped(labels.get(section.id)):
            notes.skipped_sections.append(_skipped(section))
            ledger += _entries(section, "skipped_boilerplate")
            continue
        used = _used_definitions(section, definitions)
        found, entries = _extract_section(section, llm, used)
        failed = any(entry.disposition == "failed" for entry in entries)
        if coverage.needs_second_look(labels.get(section.id), len(found.requirements), failed):
            notes.rejected_quotes += found.rejected
            found, entries = _extract_section(section, llm, used)
            rechecked.append(section.id)
            count_check_added += len(found.requirements)
            failed = any(entry.disposition == "failed" for entry in entries)
        notes.rejected_quotes += found.rejected
        requirements += found.requirements
        ledger += entries
        if not failed:
            read.append(section)

    net = coverage.keyword_net(read, requirements, llm)
    requirements += net.requirements
    notes.net_checked, notes.net_added = net.checked, len(net.requirements)
    ledger = [
        replace(entry, disposition="processed")
        if (entry.section, entry.block_index) in net.blocks
        else entry
        for entry in ledger
    ]
    # After the net, so items it found are merged and checked for conflicts too.
    requirements = consolidate.flag_conflicts(consolidate.merge_duplicates(requirements), llm)
    for entry in ledger:
        setattr(notes.coverage, entry.disposition, getattr(notes.coverage, entry.disposition) + 1)
    return requirements, ledger, rechecked, count_check_added


@dataclass
class _Found:
    requirements: list[Requirement]
    rejected: int


def _extract_section(
    section: Section, llm: LLM, definitions: list[str]
) -> tuple[_Found, list[LedgerEntry]]:
    """One section's verified requirements and its ledger entries. A refused, cut-off or
    malformed answer marks the section failed: never an empty list (plan D14)."""
    try:
        candidates = extract_step.extract(section, llm, definitions).items
    except ModelRefused:
        return _Found([], 0), _entries(section, "failed")

    blocks = {block.index: block for block in section.blocks}
    found = _Found([], 0)
    accepted: set[int] = set()
    for candidate in candidates:
        block = blocks.get(candidate.block)
        item = verify(candidate, block, f"r-{token_hex(4)}") if block else None
        if item is None:
            found.rejected += 1
            continue
        if candidate.several_requirements:
            found.requirements += split_step.split(item, llm)
        else:
            found.requirements.append(item)
        accepted.add(candidate.block)
    entries = [
        _entry(section, block, "processed" if block.index in accepted else "no_requirement")
        for block in section.blocks
    ]
    return found, entries


def _triageable(sections: list[Section], definition_ids: set[str]) -> list[Section]:
    return [section for section in sections if section.id not in definition_ids]


def _skipped(section: Section) -> SkippedSection:
    return SkippedSection(
        section_id=section.id,
        clause=section.clause,
        heading=section.heading,
        page=section.page,
        reason="Looks like boilerplate (cover, contents or legal notice)",
    )


def _entries(section: Section, disposition: str) -> list[LedgerEntry]:
    return [_entry(section, block, disposition) for block in section.blocks]


def _entry(section: Section, block: Block, disposition: str) -> LedgerEntry:
    return LedgerEntry(section.id, block.index, block.page, block.clause, disposition)


def _used_definitions(section: Section, definitions: dict[str, str]) -> list[str]:
    text = section.text.casefold()
    return [definition for term, definition in definitions.items() if term in text]


def _definitions(sections: list[Section]) -> dict[str, str]:
    """Defined term (lower case) → its definition, from the RFP's definitions sections.
    Definitions are context for the extract calls that use the term, never requirements."""
    found = {}
    for section in sections:
        for block in section.blocks:
            term = _DEFINED_TERM.search(block.text)
            if term:
                found[term[1].casefold()] = block.text
    return found
