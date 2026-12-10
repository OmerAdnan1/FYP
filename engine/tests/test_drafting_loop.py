from quorum_engine.drafting.loop import MAX_REGENERATIONS, ClaimVerdict, draft_section
from quorum_engine.drafting.types import (
    DraftClaim,
    Evidence,
    OutlineSection,
    Requirement,
    SectionDraft,
)
from quorum_engine.drafting.writer import heading_for

SECTION = OutlineSection(
    key="s-a1b2c3d4", title="Onboarding", guidance="Answer.", requirement_ids=["R5"]
)
REQUIREMENTS = [Requirement(id="R5", text="Describe onboarding.", group="Onboarding")]
EVIDENCE = [
    Evidence(evidence_id="policy#p2", source_title="Policy", location="p. 2", quote="Laptops.")
]

GOOD = "New staff get a laptop before their first day."
BAD = "Alpha is ISO 9001 certified."
CLASH = "Laptops are delivered after the first day."


def section_with(*sentences: str, body_extra: str = "") -> SectionDraft:
    body = " ".join(sentences) + body_extra
    return SectionDraft(
        markdown=f"{heading_for(SECTION)}\n\n{body}\n",
        claims=[DraftClaim(sentence=s, evidence_ids=["E1"]) for s in sentences],
    )


class ScriptedLLM:
    """Gives the queued answers in order; the last one repeats."""

    def __init__(self, *answers: SectionDraft):
        self.answers = list(answers)
        self.calls = 0

    def complete_json(self, system, user, schema):
        answer = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        return schema.model_validate(answer.model_dump())


class FakeChecker:
    """Deterministic verdicts keyed by sentence (contract §8 M5 fake mode)."""

    def __init__(self, states: dict[str, str]):
        self.states = states

    def check(self, claims, evidence):
        return [
            ClaimVerdict(state=self.states.get(c.sentence, "supported"), reason="planted")
            for c in claims
        ]


def run(llm, checker):
    return draft_section(llm, checker, SECTION, REQUIREMENTS, EVIDENCE)


def test_a_supported_section_needs_one_call():
    llm = ScriptedLLM(section_with(GOOD))

    result = run(llm, FakeChecker({}))

    assert llm.calls == 1
    assert result.regenerations == 0
    assert [c.state for c in result.claims] == ["supported"]


def test_an_unsupported_claim_becomes_a_gap_after_exactly_two_regenerations():
    llm = ScriptedLLM(section_with(GOOD, BAD))

    result = run(llm, FakeChecker({BAD: "gap"}))

    assert MAX_REGENERATIONS == 2
    assert result.regenerations == 2
    assert llm.calls == 1 + 2
    assert BAD not in result.markdown
    assert '{{< gap "' in result.markdown
    assert [c.sentence for c in result.claims] == [GOOD]  # the gap is no longer a claim
    assert result.gaps


def test_a_claim_fixed_by_a_regeneration_stops_the_loop():
    llm = ScriptedLLM(section_with(GOOD, BAD), section_with(GOOD))

    result = run(llm, FakeChecker({BAD: "gap"}))

    assert result.regenerations == 1
    assert [c.state for c in result.claims] == ["supported"]


def test_a_conflict_stays_a_conflict_for_the_reviewer():
    llm = ScriptedLLM(section_with(GOOD, CLASH))

    result = run(llm, FakeChecker({CLASH: "conflict"}))

    assert result.regenerations == 2
    states = {c.sentence: c.state for c in result.claims}
    assert states[CLASH] == "conflict"  # never Supported, never silently a Gap
    assert CLASH in result.markdown


def test_partial_claims_stay_partial_and_are_not_regenerated():
    llm = ScriptedLLM(section_with(GOOD))

    result = run(llm, FakeChecker({GOOD: "partial"}))

    assert result.regenerations == 0
    assert result.claims[0].state == "partial"


def test_a_section_that_fails_validation_twice_becomes_a_stub():
    bad_number = section_with(GOOD, body_extra=" We support 150 users.")
    llm = ScriptedLLM(bad_number)

    result = run(llm, FakeChecker({}))

    assert result.stubbed
    assert llm.calls == 2  # the first try and one retry
    assert result.markdown.startswith(heading_for(SECTION))
    assert "Section could not be drafted" in result.markdown
    assert result.claims == []


def test_a_validation_problem_is_fixed_by_the_retry():
    llm = ScriptedLLM(section_with(GOOD, body_extra=" We support 150 users."), section_with(GOOD))

    result = run(llm, FakeChecker({}))

    assert not result.stubbed
    assert llm.calls == 2


def test_a_regeneration_that_breaks_validation_keeps_the_last_valid_draft():
    llm = ScriptedLLM(
        section_with(GOOD, BAD),
        section_with(GOOD, body_extra=" We support 150 users."),
        section_with(GOOD, body_extra=" We support 150 users."),
    )

    result = run(llm, FakeChecker({BAD: "gap"}))

    assert "150" not in result.markdown
    assert BAD not in result.markdown  # still turned into a gap at the end
    assert not result.stubbed


def test_an_extra_check_such_as_the_format_check_counts_as_validation():
    llm = ScriptedLLM(section_with(GOOD))

    result = draft_section(
        llm,
        FakeChecker({}),
        SECTION,
        REQUIREMENTS,
        EVIDENCE,
        extra_check=lambda draft: ["A code cell is not allowed."],
    )

    assert result.stubbed


def test_a_gap_replaces_the_sentence_in_the_body_not_the_heading():
    sentence = "Onboarding"  # also the heading's title
    draft = SectionDraft(
        markdown=f"{heading_for(SECTION)}\n\nOnboarding\n",
        claims=[DraftClaim(sentence=sentence, evidence_ids=["E1"])],
    )

    result = run(ScriptedLLM(draft), FakeChecker({sentence: "gap"}))

    assert result.markdown.startswith(heading_for(SECTION))
    assert '{{< gap "' in result.markdown


def test_final_text_that_fails_the_format_check_becomes_a_stub():
    llm = ScriptedLLM(section_with(GOOD, BAD))

    # Passes while drafting; fails once a gap shortcode has been put in.
    def format_check(draft):
        return ["bad shortcode"] if "{{< gap" in draft.markdown else []

    result = draft_section(
        llm, FakeChecker({BAD: "gap"}), SECTION, REQUIREMENTS, EVIDENCE, extra_check=format_check
    )

    assert result.stubbed
