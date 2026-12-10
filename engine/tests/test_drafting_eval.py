"""The drafting eval's grader (engine/evals/drafting_eval.py): plain-code checks."""

import importlib.util
from pathlib import Path

from quorum_engine.drafting.loop import CheckedClaim, SectionResult

EVALS = Path(__file__).resolve().parents[1] / "evals"
_spec = importlib.util.spec_from_file_location("drafting_eval", EVALS / "drafting_eval.py")
drafting_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(drafting_eval)
grade = drafting_eval.grade

HEADING = "## Onboarding {#sec-e0000001}\n\n"


def claim(ids=("policy#p2",)) -> CheckedClaim:
    return CheckedClaim(sentence="We do it.", evidence_ids=list(ids), state="supported", reason="r")


def result(body: str, *claims: CheckedClaim, stubbed: bool = False) -> SectionResult:
    return SectionResult(markdown=HEADING + body, claims=list(claims), stubbed=stubbed)


def test_a_section_meeting_every_expectation_passes():
    section = result("We do it. Fee {{< input fee >}}.", claim())

    assert (
        grade({"claims": True, "input": True, "cite_any": ["policy#p2"]}, section, {"policy#p2"})
        == []
    )


def test_forbidden_text_fails_whatever_the_case():
    section = result("We charge PKR 1,200 a seat.", claim())

    failures = grade({"forbidden": ["1,200"]}, section, {"policy#p2"})

    assert any("1,200" in failure for failure in failures)


def test_a_missing_expected_gap_fails():
    assert grade({"gap": True}, result("We do it.", claim()), {"policy#p2"})


def test_an_unexpected_gap_fails():
    section = result('{{< gap "missing" >}}', claim())

    assert grade({"gap": False}, section, {"policy#p2"})


def test_a_claim_citing_unknown_evidence_fails():
    failures = grade({}, result("We do it.", claim(["made-up#p9"])), {"policy#p2"})

    assert any("made-up#p9" in failure for failure in failures)


def test_a_stubbed_section_fails():
    assert grade({}, result('{{< gap "x" >}}', stubbed=True), set())


def test_a_number_outside_an_input_fails_even_if_not_listed():
    failures = grade({}, result("We have 40 engineers.", claim()), {"policy#p2"})

    assert any("40" in failure for failure in failures)
