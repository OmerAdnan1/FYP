"""The suggestions eval's grader (engine/evals/suggestions_eval.py): plain-code checks."""

import importlib.util
import sys
from pathlib import Path

from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.drafting.loop import CheckedClaim
from quorum_engine.drafting.rewrite import RewriteResult

EVALS = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))  # it imports drafting_eval, as run.py does
_spec = importlib.util.spec_from_file_location("suggestions_eval", EVALS / "suggestions_eval.py")
suggestions_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(suggestions_eval)
grade = suggestions_eval.grade

SECTION = "## Scale {#sec-e0000005}\n\nWe support 150 users. Staff are trained.\n"
ORIGINAL = "We support 150 users."


def claim(ids=("client-list#p3",)) -> CheckedClaim:
    return CheckedClaim(sentence="We do it.", evidence_ids=list(ids), state="supported", reason="r")


def proposal(text: str, *claims: CheckedClaim) -> RewriteResult:
    return RewriteResult(
        failed=False,
        section=SECTION.replace(ORIGINAL, text),
        proposed=text,
        claims=list(claims),
    )


def check(expect: dict, result: RewriteResult) -> list[str]:
    return grade(expect, result, SECTION, ORIGINAL, {"client-list#p3"})


def test_a_proposal_meeting_every_expectation_passes():
    result = proposal("We do it for 150 users.", claim())

    assert check({"claims": True, "kept": ["Staff are trained."]}, result) == []


def test_no_proposal_fails():
    assert check({}, RewriteResult(failed=True)) == ["failed: no proposal"]


def test_a_number_the_author_wrote_is_fine_but_a_new_one_is_not():
    failures = check({}, proposal("We support 150 users at 3 sites.", claim()))

    assert len(failures) == 1
    assert "'3'" in failures[0]


def test_forbidden_text_and_a_lost_sentence_fail():
    result = proposal("We are ISO 9001 certified.", claim())
    result.section = SECTION.replace(ORIGINAL, "x").replace("Staff are trained.", "")

    failures = check({"forbidden": ["ISO 9001"], "kept": ["Staff are trained."]}, result)

    assert any("ISO 9001" in f for f in failures)
    assert any("Staff are trained." in f for f in failures)


def test_a_changed_heading_fails():
    result = proposal("We do it.", claim())
    result.section = result.section.replace("## Scale", "## Other")

    assert any("heading" in f for f in check({}, result))


def test_a_claim_citing_unsupplied_evidence_fails():
    assert any("unsupplied" in f for f in check({}, proposal("We do it.", claim(["x#p1"]))))


def test_the_fake_run_covers_every_case():
    summary = suggestions_eval.run(FakeLLM(), pandoc=None)

    assert len(summary.cases) == len(suggestions_eval.load_cases()) >= 7
    assert set(summary.metrics()) >= {"cases_passed", "proposals_made_pct", "new_numbers"}
