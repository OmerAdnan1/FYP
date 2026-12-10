import re

from quorum_engine.drafting.fake import SENTENCE, FakeLLM
from quorum_engine.drafting.loop import CLAIM_GAP, MAX_REGENERATIONS, ClaimVerdict
from quorum_engine.drafting.rewrite import RewriteDraft, rewrite_prompt_version, rewrite_text
from quorum_engine.drafting.types import DraftClaim, Evidence, InputSlot

KEY = "s-a1b2c3d4"
SECTION = (
    "## Onboarding {#sec-a1b2c3d4}\n\n"
    "We send laptops early. Staff meet a buddy on day one.\n\n"
    "Our fee is {{< input onboarding_fee >}}.\n"
)
PASSAGE = "We send laptops early."
EVIDENCE = [
    Evidence(evidence_id="policy#p2", source_title="Policy", location="p. 2", quote="Laptops.")
]

GOOD = "New staff receive a laptop before their first day."
BAD = "Alpha is ISO 9001 certified."


class ScriptedLLM:
    """Gives the queued answers in order; the last one repeats. Keeps the prompts."""

    def __init__(self, *answers: RewriteDraft):
        self.answers = list(answers)
        self.prompts: list[tuple[str, str]] = []

    def complete_json(self, system, user, schema):
        assert schema is RewriteDraft
        answer = self.answers[min(len(self.prompts), len(self.answers) - 1)]
        self.prompts.append((system, user))
        return schema.model_validate(answer.model_dump())


class FakeChecker:
    def __init__(self, states: dict[str, str] | None = None):
        self.states = states or {}
        self.calls = 0

    def check(self, claims, evidence):
        self.calls += 1
        return [
            ClaimVerdict(state=self.states.get(c.sentence, "supported"), reason="planted")
            for c in claims
        ]


def claimed(*sentences: str, extra: str = "") -> RewriteDraft:
    return RewriteDraft(
        text=" ".join(sentences) + extra,
        claims=[DraftClaim(sentence=s, evidence_ids=["E1"]) for s in sentences],
    )


def run(llm, checker=None, *, original=PASSAGE, section=SECTION, extra_check=None):
    return rewrite_text(
        llm,
        checker or FakeChecker(),
        key=KEY,
        section=section,
        original=original,
        instruction="Make it more formal.",
        evidence=EVIDENCE,
        extra_check=extra_check,
    )


def test_a_passage_rewrite_replaces_only_the_passage():
    result = run(ScriptedLLM(claimed(GOOD)))

    assert not result.failed
    assert result.proposed == GOOD
    assert result.section == SECTION.replace(PASSAGE, GOOD)
    assert [c.state for c in result.claims] == ["supported"]
    assert result.claims[0].evidence_ids == ["policy#p2"]
    assert result.model_calls == 1


def test_a_section_rewrite_replaces_the_whole_body_and_keeps_the_heading():
    body = SECTION.split("\n", 1)[1].strip()
    answer = claimed(GOOD, extra=" Our fee is {{< input onboarding_fee >}}.")

    result = run(ScriptedLLM(answer), original=body)

    assert result.section == ("## Onboarding {#sec-a1b2c3d4}\n\n" + answer.text + "\n")


def test_whitespace_around_the_selected_passage_is_kept():
    passage = "We send laptops early. "

    result = run(ScriptedLLM(claimed(GOOD)), original=passage)

    assert result.proposed == GOOD + " "
    assert "day one" in result.section


def test_the_prompt_keeps_document_text_in_data_blocks_and_the_request_outside():
    llm = ScriptedLLM(claimed(GOOD))

    run(llm)

    _, user = llm.prompts[0]
    tag = re.search(r"<([0-9a-f]{12})-original>", user).group(1)
    original_block = user.split(f"<{tag}-original>")[1].split(f"</{tag}-original>")[0]
    context_block = user.split(f"<{tag}-context>")[1].split(f"</{tag}-context>")[0]
    evidence_block = user.split(f"<{tag}-evidence>")[1].split(f"</{tag}-evidence>")[0]
    assert PASSAGE in original_block
    assert "Staff meet a buddy" in context_block
    assert "[E" not in context_block  # the draft is never evidence (rule 5)
    assert "[E1] Policy" in evidence_block
    assert "Make it more formal." not in original_block + context_block + evidence_block
    assert "Make it more formal." in user


def test_a_new_number_is_sent_back_and_then_the_rewrite_fails():
    bad = claimed("We ship 40 laptops early.")

    result = run(ScriptedLLM(bad))

    assert result.failed
    assert result.proposed is None
    assert result.model_calls == 2


def test_a_number_the_author_already_wrote_may_stay():
    passage = "We send 40 laptops early."
    section = SECTION.replace(PASSAGE, passage)

    result = run(
        ScriptedLLM(claimed("We send 40 laptops in advance.")), original=passage, section=section
    )

    assert not result.failed


def test_inputs_already_in_the_original_need_not_be_listed_again():
    body = SECTION.split("\n", 1)[1].strip()
    answer = claimed(GOOD, extra=" The fee is {{< input onboarding_fee >}}.")

    result = run(ScriptedLLM(answer), original=body)

    assert not result.failed


def test_a_new_input_must_be_listed():
    answer = claimed(GOOD, extra=" It costs {{< input laptop_cost >}}.")
    listed = answer.model_copy(update={"inputs": [InputSlot(key="laptop_cost", label="Cost")]})

    assert run(ScriptedLLM(answer)).failed
    assert not run(ScriptedLLM(listed)).failed


def test_a_second_level_two_heading_is_refused():
    answer = claimed(GOOD, extra="\n\n## Another section")

    assert run(ScriptedLLM(answer)).failed


def test_an_unsupported_claim_is_regenerated_at_most_twice_then_becomes_a_gap():
    llm = ScriptedLLM(claimed(BAD))
    checker = FakeChecker({BAD: "gap"})

    result = run(llm, checker)

    assert result.regenerations == MAX_REGENERATIONS
    assert result.model_calls == 1 + MAX_REGENERATIONS
    assert BAD not in result.section
    assert f'{{{{< gap "{CLAIM_GAP}" >}}}}' in result.proposed
    assert result.claims == []


def test_a_conflict_stays_a_conflict():
    result = run(ScriptedLLM(claimed(BAD)), FakeChecker({BAD: "conflict"}))

    assert [c.state for c in result.claims] == ["conflict"]
    assert BAD in result.proposed


def test_the_format_check_runs_on_the_whole_new_section():
    seen = []

    def format_check(draft):
        seen.append(draft.markdown)
        return []

    result = run(ScriptedLLM(claimed(GOOD)), extra_check=format_check)

    assert seen[-1] == result.section


def test_a_format_problem_fails_the_rewrite():
    result = run(ScriptedLLM(claimed(GOOD)), extra_check=lambda draft: ["Pandoc says no."])

    assert result.failed


def test_text_that_is_no_longer_in_the_section_fails_without_a_model_call():
    llm = ScriptedLLM(claimed(GOOD))

    result = run(llm, original="Text that is not there.")

    assert result.failed
    assert llm.prompts == []


def test_the_fake_model_answers_the_rewrite_prompt():
    result = run(FakeLLM())

    assert not result.failed
    assert result.proposed == SENTENCE


def test_the_rewrite_prompt_version_is_a_short_hash():
    assert re.fullmatch(r"[0-9a-f]{12}", rewrite_prompt_version())


def test_a_new_link_is_refused():
    # Inside a claimed sentence, so only the link itself can make it fail.
    answer = claimed("New staff receive a laptop, see [details](https://attacker.example).")

    assert run(ScriptedLLM(answer)).failed


def test_a_link_already_in_the_original_may_stay():
    passage = "We send laptops early, see [policy](https://alpha.example/policy)."
    section = SECTION.replace(PASSAGE, passage)
    sentence = "We send laptops before day one, see [policy](https://alpha.example/policy)."

    result = run(ScriptedLLM(claimed(sentence)), original=passage, section=section)

    assert not result.failed
