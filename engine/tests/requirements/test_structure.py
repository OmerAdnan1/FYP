import json
from pathlib import Path

from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.requirements.pipeline import extract_requirements


def test_beta_prescribed_sections_follow_the_seed_key():
    seed = Path(__file__).resolve().parents[3] / "seed/rfp/beta-rfp-2026-21"
    key = json.loads((seed / "structure-key.json").read_text(encoding="utf-8"))
    result = extract_requirements(
        (seed / "beta-rfp-2026-21.pdf").read_bytes(), FakeLLM(), model="fake"
    )
    assert [section.title for section in result.structure.sections] == [
        section["title"] for section in key["sections"]
    ]
    assert result.structure.sections[0].page_limit == 30
    assert sum(section.kind == "form" for section in result.structure.sections) == 2
    assert any(rule.topic == "file" and "PDF" in rule.text for rule in result.structure.rules)
    assert result.metadata.deadline_text == key["metadata"]["deadline_text"]


def test_invented_section_title_is_rejected():
    from quorum_engine.requirements.document import Block, Section
    from quorum_engine.requirements.structure import OutlineAnswer, Part, extract_structure

    class Model:
        def complete_json(self, system, user, schema):
            return OutlineAnswer(sections=[Part(title="Invented Housing Plan")])

    block = Block(0, "Please provide two forms.", 1, "1", ["Forms"])
    section = Section("S1", "1", "Forms", ["Forms"], 1, [block])
    outline, rejected = extract_structure([section], {}, Model())
    assert outline.sections == []
    assert rejected == 1
