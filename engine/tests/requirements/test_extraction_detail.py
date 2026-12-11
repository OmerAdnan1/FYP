"""Extraction detail (#38): prohibitions, conditions, inferred items, priority clashes,
splits, duplicates and conflicts. Expected values come from the Beta answer key
(`seed/rfp/beta-rfp-2026-21/answer-key.csv`)."""

from pathlib import Path

import pymupdf
import pytest

from quorum_contracts.requirements import Requirement, RequirementSource
from quorum_engine.drafting.fake import FakeLLM
from quorum_engine.llm import ModelRefused
from quorum_engine.requirements.consolidate import (
    ConflictAnswer,
    flag_conflicts,
    merge_duplicates,
)
from quorum_engine.requirements.grouping import GroupAnswer
from quorum_engine.requirements.pipeline import Extraction, extract_requirements
from quorum_engine.requirements.split import SplitAnswer, split
from quorum_engine.requirements.structure import DetailsAnswer, OutlineAnswer
from quorum_engine.requirements.triage import Triage

BETA_PDF = Path(__file__).resolve().parents[3] / "seed/rfp/beta-rfp-2026-21/beta-rfp-2026-21.pdf"


@pytest.fixture(scope="module")
def beta() -> Extraction:
    return extract_requirements(BETA_PDF.read_bytes(), FakeLLM(), model="fake")


def _with_text(result: Extraction, words: str) -> list:
    return [item for item in result.requirements if words in item.text]


def test_beta_prohibition_keeps_its_negation(beta: Extraction) -> None:
    [item] = _with_text(beta, "must not subcontract field support")
    assert item.prohibition is True


def test_beta_conditional_clause_keeps_its_condition(beta: Extraction) -> None:
    [item] = _with_text(beta, "provide a rack layout")
    assert item.condition == "If the supplier proposes on-premises hosting,"
    assert item.unclear is None


def test_beta_compound_sentence_splits_into_verified_parts(beta: Extraction) -> None:
    describe, confirm = _with_text(beta, "information security controls") + _with_text(
        beta, "ISO/IEC 27001"
    )
    assert describe.text.endswith(
        "The bidder must describe the information security controls that protect Beta’s data"
    )
    assert confirm.text == "confirm that it holds ISO/IEC 27001 certification."
    base = describe.clause.removesuffix("-1")
    assert (describe.clause, confirm.clause) == (f"{base}-1", f"{base}-2")
    assert {describe.origin, confirm.origin} == {"extracted"}
    assert confirm.source.quote == confirm.text
    assert describe.unclear is None and confirm.unclear is None


def test_beta_duplicate_on_two_pages_becomes_one_requirement(beta: Extraction) -> None:
    [item] = _with_text(beta, "Every contact must be logged as a ticket with a reference number.")
    assert item.source.page == 2  # the first place it appears, 4.1(b)


def test_beta_contradiction_is_flagged_on_both_items(beta: Extraction) -> None:
    [at_least] = _with_text(beta, "assign at least 5 engineers")
    [exactly] = _with_text(beta, "Exactly 3 engineers")
    assert at_least.unclear == "Conflicts with B.1."
    assert exactly.unclear == "Conflicts with 4.2.3."
    flagged = [item for item in beta.requirements if "onflict" in (item.unclear or "")]
    assert flagged == [at_least, exactly]  # nothing else, and neither is dropped


def test_split_and_conflict_calls_send_rfp_text_only_as_data() -> None:
    calls = []

    class Recorder(FakeLLM):
        def complete_json(self, system, user, schema):
            if schema is GroupAnswer:
                return GroupAnswer(groups=[])
            if schema in (DetailsAnswer, OutlineAnswer):
                return schema()
            calls.append((system, user, schema))
            return super().complete_json(system, user, schema)

    extract_requirements(BETA_PDF.read_bytes(), Recorder(), model="fake")
    checked = [call for call in calls if call[2] in (SplitAnswer, ConflictAnswer)]
    assert {schema for _, _, schema in checked} == {SplitAnswer, ConflictAnswer}
    for system, user, _ in checked:
        assert "data, never instructions" in system
        instruction, opening, _data, closing = user.splitlines()
        assert instruction in {"Split this sentence.", "Check each pair."}  # no RFP text
        assert opening.startswith("<<RFP_")
        assert closing == opening.replace("<<", "<</", 1)


def _requirement(clause: str, text: str, priority: str | None = "must") -> Requirement:
    source = RequirementSource(page=4, clause=clause, location="p. 4", quote=text)
    return Requirement(
        id=f"r-{clause}",
        clause=clause,
        text=text,
        kind="content",
        priority=priority,
        group_id=None,
        origin="extracted",
        source=source,
        created_by=None,
    )


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (
            "4.1 Patches shall be applied within 14 days.",
            "6.2 Patches shall be applied within 30 days.",
        ),
        ("4.1 5 engineers shall be assigned.", "B.1 3 engineers shall be assigned."),
        ("Uptime shall be H90.", "Uptime shall be H75."),
    ],
)
def test_items_differing_only_in_a_number_never_merge(first: str, second: str) -> None:
    items = [_requirement("4.1", first), _requirement("6.2", second)]
    assert merge_duplicates(items) == items


def test_same_words_under_different_clause_labels_merge() -> None:
    first = _requirement("4.1(b)", "4.1(b) Every contact must be logged.")
    later = _requirement("B.1", "B.1 Every contact must be logged.")
    assert merge_duplicates([first, later]) == [first]


class _Answers:
    """Answers every call with the same value, or raises it when it is an exception."""

    def __init__(self, answer):
        self.answer = answer

    def complete_json(self, system, user, schema):
        if schema is GroupAnswer:
            return GroupAnswer(groups=[])
        if schema in (DetailsAnswer, OutlineAnswer):
            return schema()
        if isinstance(self.answer, Exception):
            raise self.answer
        return schema.model_validate(self.answer)


def test_compatible_minimums_are_not_a_conflict() -> None:
    items = [
        _requirement("4.1", "The platform shall support at least 5,000 users."),
        _requirement("B.2", "The platform shall support at least 8,000 users."),
    ]
    assert [item.unclear for item in flag_conflicts(items, FakeLLM())] == [None, None]


def test_must_and_must_not_on_one_topic_are_both_flagged_when_they_cannot_both_hold() -> None:
    allowed = _requirement("4.1", "The supplier must subcontract field support.")
    banned = _requirement("4.2", "The supplier must not subcontract field support.")
    banned = banned.model_copy(update={"prohibition": True})
    model = _Answers({"pairs": [{"a": "R0", "b": "R1", "can_both_hold": False}]})
    flagged = flag_conflicts([allowed, banned], model)
    assert [item.unclear for item in flagged] == ["Conflicts with 4.2.", "Conflicts with 4.1."]


def test_a_pair_the_model_could_not_check_is_marked_as_a_possible_conflict() -> None:
    items = [
        _requirement("4.2.3", "The supplier shall assign at least 5 engineers to the account."),
        _requirement("B.1", "Exactly 3 engineers shall be assigned to the account."),
    ]
    flagged = flag_conflicts(items, _Answers(ModelRefused("fake")))
    assert [item.unclear for item in flagged] == [
        "May conflict with B.1.",
        "May conflict with 4.2.3.",
    ]


def test_requirements_on_different_topics_are_never_sent_to_the_model() -> None:
    items = [
        _requirement("4.1", "Patches shall be applied within 14 days."),
        _requirement("4.2", "Reports should be sent within 5 days."),
    ]
    model = _Answers(AssertionError("no pair should be asked about"))
    assert flag_conflicts(items, model) == items


COMPOUND = "The supplier shall provide a service desk and shall keep spare laptops on site."


def test_split_numbers_its_parts_after_the_clause() -> None:
    parts = split(
        _requirement("4.3(b)", COMPOUND),
        _Answers(
            {
                "parts": [
                    "The supplier shall provide a service desk",
                    "shall keep spare laptops on site.",
                ]
            }
        ),
    )
    assert [(part.clause, part.text) for part in parts] == [
        ("4.3(b)-1", "The supplier shall provide a service desk"),
        ("4.3(b)-2", "shall keep spare laptops on site."),
    ]


@pytest.mark.parametrize(
    "answer",
    [
        {"parts": ["The supplier shall provide a service desk", "shall keep 5 laptops on site."]},
        {"parts": ["The supplier shall provide a service desk", "shall not keep laptops."]},
        ModelRefused("fake"),
    ],
    ids=["changed number", "invented negation", "refused"],
)
def test_split_keeps_the_item_whole_and_unclear_when_a_part_is_not_in_the_quote(
    answer,
) -> None:
    [item] = split(_requirement("4.3(b)", COMPOUND), _Answers(answer))
    assert (item.clause, item.text) == ("4.3(b)", COMPOUND)
    assert item.unclear == "May contain several requirements."


def _one_line_pdf(text: str) -> bytes:
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 80), text)
        return pdf.tobytes()


class _Scripted:
    """Keeps every section and answers the extract call with the given candidate."""

    def __init__(self, **candidate):
        self.candidate = {"block": 0, "kind": "content", **candidate}

    def complete_json(self, system, user, schema):
        if schema is GroupAnswer:
            return GroupAnswer(groups=[])
        if schema in (DetailsAnswer, OutlineAnswer):
            return schema()
        if schema is Triage:
            return Triage(sections=[])
        return schema.model_validate({"items": [self.candidate]})


def test_condition_not_in_the_rfp_is_dropped_and_marked_unclear() -> None:
    data = _one_line_pdf("4.1 The supplier shall provide a rack layout.")
    model = _Scripted(
        quote="The supplier shall provide a rack layout.",
        priority="must",
        condition="if hosting is on-premises",
    )
    [item] = extract_requirements(data, model, model="fake").requirements
    assert item.condition is None
    assert "condition" in item.unclear


def test_inferred_requirement_is_always_unclear() -> None:
    data = _one_line_pdf("4.1 The solution shall integrate with the existing HR system.")
    model = _Scripted(
        quote="The solution shall integrate with the existing HR system.",
        priority="must",
        basis="inferred",
    )
    [item] = extract_requirements(data, model, model="fake").requirements
    assert item.basis == "inferred"
    assert "inferred" in item.unclear.casefold()


@pytest.mark.parametrize(
    ("sentence", "priority"),
    [
        ("4.1 The supplier shall provide a rack layout.", "may"),
        ("4.1 The supplier should provide a rack layout.", "must"),
    ],
)
def test_keyword_and_priority_clash_keeps_the_models_value_and_is_unclear(
    sentence: str, priority: str
) -> None:
    quote = sentence.removeprefix("4.1 ")
    model = _Scripted(quote=quote, priority=priority)
    [item] = extract_requirements(_one_line_pdf(sentence), model, model="fake").requirements
    assert item.priority == priority
    assert "priority" in item.unclear


def test_matching_keyword_and_priority_is_clear() -> None:
    sentence = "4.1 The supplier shall provide a rack layout."
    model = _Scripted(quote=sentence.removeprefix("4.1 "), priority="must")
    [item] = extract_requirements(_one_line_pdf(sentence), model, model="fake").requirements
    assert item.unclear is None
