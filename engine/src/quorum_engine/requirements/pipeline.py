"""Read an uploaded PDF and verify candidate requirements section by section."""

from pydantic import BaseModel

from quorum_contracts.requirements import ExtractionNotes, Requirement
from quorum_engine.llm import LLM
from quorum_engine.requirements.extract import PROMPT_VERSION, extract
from quorum_engine.requirements.injection import scan
from quorum_engine.requirements.read_pdf import read_pdf
from quorum_engine.requirements.segment import segment
from quorum_engine.requirements.verify import verify


class Extraction(BaseModel):
    requirements: list[Requirement]
    notes: ExtractionNotes


def extract_requirements(data: bytes, llm: LLM, *, model: str) -> Extraction:
    lines, ignored = scan(read_pdf(data))
    notes = ExtractionNotes(
        model=model, prompt_version=PROMPT_VERSION, ignored_instruction_lines=ignored
    )
    requirements = []
    for section in segment(lines):
        blocks = {block.index: block for block in section.blocks}
        accepted = set()
        for candidate in extract(section, llm).items:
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
