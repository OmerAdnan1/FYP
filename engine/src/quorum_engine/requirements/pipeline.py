"""Read an uploaded PDF and verify candidate requirements section by section."""

import re

from pydantic import BaseModel

from quorum_contracts.requirements import ExtractionNotes, Requirement
from quorum_engine.llm import LLM
from quorum_engine.requirements.document import Section
from quorum_engine.requirements.extract import PROMPT_VERSION, extract
from quorum_engine.requirements.injection import scan
from quorum_engine.requirements.read_pdf import read_pdf
from quorum_engine.requirements.segment import segment
from quorum_engine.requirements.verify import verify

_DEFINITIONS_HEADING = re.compile(r"\bdefinitions\b", re.IGNORECASE)
# '"Service Desk" means …', with straight or curly quotes (rendered RFPs use curly ones).
_DEFINED_TERM = re.compile(r"[\"'“”‘’]([^\"'“”‘’]+)[\"'“”‘’]\s+(?:means|refers to|is)\b", re.I)


class Extraction(BaseModel):
    requirements: list[Requirement]
    notes: ExtractionNotes


def extract_requirements(data: bytes, llm: LLM, *, model: str) -> Extraction:
    lines, ignored = scan(read_pdf(data))
    notes = ExtractionNotes(
        model=model, prompt_version=PROMPT_VERSION, ignored_instruction_lines=ignored
    )
    requirements = []
    sections = segment(lines)
    definition_sections = {s.id for s in sections if _DEFINITIONS_HEADING.search(s.heading)}
    definitions = _definitions([s for s in sections if s.id in definition_sections])
    for section in sections:
        if section.id in definition_sections:
            notes.coverage.no_requirement += len(section.blocks)
            continue
        relevant = [
            definition
            for term, definition in definitions.items()
            if term in section.text.casefold()
        ]
        blocks = {block.index: block for block in section.blocks}
        accepted = set()
        for candidate in extract(section, llm, relevant).items:
            block = blocks.get(candidate.block)
            item = verify(candidate, block, f"R{len(requirements) + 1}") if block else None
            if item is None:
                notes.rejected_quotes += 1
                continue
            requirements.append(item)
            accepted.add(candidate.block)
        notes.coverage.processed += len(accepted)
        notes.coverage.no_requirement += len(blocks) - len(accepted)
    return Extraction(requirements=requirements, notes=notes)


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
