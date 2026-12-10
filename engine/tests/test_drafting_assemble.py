import json
import re
from datetime import UTC, datetime

from quorum_engine.drafting.assemble import claims_file, count_states, coverage, section_state
from quorum_engine.drafting.loop import CheckedClaim, SectionResult
from quorum_engine.drafting.types import Evidence, OutlineSection, Requirement

NOW = datetime(2026, 12, 10, 9, 30, tzinfo=UTC)
EVIDENCE = [
    Evidence(evidence_id="policy#p2", source_title="Policy v4", location="p. 2", quote="Laptops."),
    Evidence(evidence_id="sla#p1", source_title="SLA", location="p. 1", quote="Desk hours."),
]


def claim(state: str, sentence: str = "We do it.", ids=("policy#p2",)) -> CheckedClaim:
    return CheckedClaim(sentence=sentence, evidence_ids=list(ids), state=state, reason="r")


def result(*claims: CheckedClaim, markdown: str = "## T {#sec-1}\n\nText.\n", **extra):
    return SectionResult(markdown=markdown, claims=list(claims), **extra)


def test_the_claims_file_follows_contract_4_5():
    data = json.loads(claims_file(result(claim("supported"), regenerations=1), EVIDENCE, NOW))

    [entry] = data["claims"]
    assert re.fullmatch(r"c-[0-9a-f]{8}", entry["id"])
    assert entry["sentence"] == "We do it."
    assert entry["state"] == "supported"
    assert entry["evidence"] == [
        {
            "evidence_id": "policy#p2",
            "source_title": "Policy v4",
            "location": "p. 2",
            "quote": "Laptops.",
        }
    ]
    assert entry["regenerations"] == 1
    assert entry["checked_at"] == "2026-12-10T09:30:00Z"


def test_a_section_without_claims_has_no_claims_file():
    assert claims_file(result(), EVIDENCE, NOW) is None


def test_section_state_takes_the_worst_case():
    assert section_state(result(claim("supported"))) == "supported"
    assert section_state(result(claim("supported"), claim("partial"))) == "partial"
    assert section_state(result(claim("supported"), claim("conflict"))) == "conflict"
    assert section_state(result(claim("supported"), gaps=["x"])) == "gap"
    assert section_state(result(stubbed=True, gaps=["x"])) == "gap"
    assert section_state(result()) == "gap"  # nothing supported at all
    with_input = result(claim("supported"), markdown="Fee: {{< input fee >}}.")
    assert section_state(with_input) == "missing_input"


def test_coverage_gives_each_requirement_its_section_state():
    sections = [
        OutlineSection(key="s-00000001", title="Desk", guidance="g", requirement_ids=["R1", "R3"]),
        OutlineSection(key="s-00000002", title="Field", guidance="g", requirement_ids=["R2"]),
    ]
    requirements = [
        Requirement(id="R1", text="a", group="Desk"),
        Requirement(id="R2", text="b", group="Field"),
        Requirement(id="R3", text="c", group="Desk"),
        Requirement(id="R4", text="d", group="Fax", not_applicable=True),
    ]
    results = {"s-00000001": result(claim("supported")), "s-00000002": result(claim("conflict"))}

    rows = coverage(sections, results, requirements)

    assert rows == [
        {"requirement_id": "R1", "state": "supported", "section_key": "s-00000001"},
        {"requirement_id": "R2", "state": "conflict", "section_key": "s-00000002"},
        {"requirement_id": "R3", "state": "supported", "section_key": "s-00000001"},
        {"requirement_id": "R4", "state": "not_applicable", "section_key": None},
    ]
    assert count_states(rows) == {
        "supported": 2,
        "partial": 0,
        "conflict": 1,
        "gap": 0,
        "missing_input": 0,
        "not_applicable": 1,
    }
