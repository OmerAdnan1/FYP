import pytest
from pydantic import BaseModel

from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.drafting.types import Evidence, OutlineSection, Requirement
from quorum_engine.drafting.validate import validate
from quorum_engine.drafting.writer import write_section

SECTION = OutlineSection(
    key="s-a1b2c3d4", title="Onboarding", guidance="Answer.", requirement_ids=["R5"]
)
REQUIREMENTS = [Requirement(id="R5", text="Describe onboarding.", group="Onboarding")]
EVIDENCE = [
    Evidence(
        evidence_id="sales-deck-2023#p1",
        source_title="Sales deck 2023",
        location="p. 1",
        quote="Laptops ship in 5 days.",
    )
]


def test_the_fake_writes_a_section_that_passes_validation():
    draft = write_section(FakeLLM(), SECTION, REQUIREMENTS, EVIDENCE)

    problems = validate(
        draft, key=SECTION.key, title=SECTION.title, evidence_ids={"sales-deck-2023#p1"}
    )
    assert problems == []
    assert draft.claims[0].evidence_ids == ["sales-deck-2023#p1"]


def test_the_fake_writes_a_gap_when_there_is_no_evidence():
    draft = write_section(FakeLLM(), SECTION, REQUIREMENTS, [])

    assert draft.claims == []
    assert '{{< gap "' in draft.markdown
    assert validate(draft, key=SECTION.key, title=SECTION.title, evidence_ids=set()) == []


def test_the_fake_is_deterministic():
    first = write_section(FakeLLM(), SECTION, REQUIREMENTS, EVIDENCE)
    second = write_section(FakeLLM(), SECTION, REQUIREMENTS, EVIDENCE)

    assert first == second


def test_the_fake_only_knows_section_drafts():
    class Other(BaseModel):
        x: int

    with pytest.raises(NotImplementedError):
        FakeLLM().complete_json("s", "u", Other)
