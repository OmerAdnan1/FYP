import pytest

from quorum_engine.drafting.types import DraftClaim, InputSlot, SectionDraft
from quorum_engine.drafting.validate import find_numbers, validate

KEY = "s-a1b2c3d4"
TITLE = "Onboarding"
HEADING = "## Onboarding {#sec-a1b2c3d4}"
EVIDENCE_IDS = {"E1", "E2"}

GOOD_SENTENCE = "New staff get a laptop and accounts before their first day."


def draft(body: str, claims=None, inputs=None, heading: str = HEADING) -> SectionDraft:
    return SectionDraft(
        markdown=f"{heading}\n\n{body}\n",
        claims=claims if claims is not None else [],
        inputs=inputs or [],
    )


def problems_for(section: SectionDraft) -> list[str]:
    return validate(section, key=KEY, title=TITLE, evidence_ids=EVIDENCE_IDS)


def test_a_clean_section_has_no_problems():
    section = draft(
        f"{GOOD_SENTENCE} The fee is {{{{< input onboarding_fee >}}}}.",
        claims=[DraftClaim(sentence=GOOD_SENTENCE, evidence_ids=["E1"])],
        inputs=[InputSlot(key="onboarding_fee", label="Onboarding fee")],
    )

    assert problems_for(section) == []


def test_a_claim_not_found_word_for_word_is_a_problem():
    section = draft(
        GOOD_SENTENCE,
        claims=[DraftClaim(sentence="New staff get a phone.", evidence_ids=["E1"])],
    )

    assert any("not found" in p for p in problems_for(section))


def test_an_evidence_id_that_was_not_supplied_is_a_problem():
    section = draft(GOOD_SENTENCE, claims=[DraftClaim(sentence=GOOD_SENTENCE, evidence_ids=["E9"])])

    assert any("E9" in p for p in problems_for(section))


def test_a_claim_without_evidence_is_a_problem():
    section = draft(GOOD_SENTENCE, claims=[DraftClaim(sentence=GOOD_SENTENCE, evidence_ids=[])])

    assert any("no evidence" in p for p in problems_for(section))


@pytest.mark.parametrize(
    "heading",
    [
        "## Onboarding",  # no id
        "## Onboarding {#sec-ffffffff}",  # another section's id
        "# Onboarding {#sec-a1b2c3d4}",  # wrong level
        "## Something else {#sec-a1b2c3d4}",  # not the outline's title
    ],
)
def test_the_section_must_start_with_its_own_heading(heading):
    assert problems_for(draft(GOOD_SENTENCE, heading=heading))


def test_a_second_level_two_heading_is_a_problem():
    section = draft(f"{GOOD_SENTENCE}\n\n## Another part {{#sec-a1b2c3d4-x}}\n\nText.")

    assert any("heading" in p for p in problems_for(section))


def test_raw_html_is_a_problem():
    section = draft("<div>Hidden</div> text.")

    assert any("HTML" in p for p in problems_for(section))


def test_an_input_used_but_not_declared_is_a_problem():
    section = draft("The fee is {{< input onboarding_fee >}}.")

    assert any("onboarding_fee" in p for p in problems_for(section))


# --- the number guard (report rule 4) ---------------------------------------------------


@pytest.mark.parametrize(
    "text, kind",
    [
        ("The fee is PKR 1,200 per seat.", "price"),
        ("The fee is Rs. 1,200 per seat.", "price"),
        ("The fee is $1,200.", "price"),
        ("The fee is 2,450,000 PKR per month.", "price"),
        ("We start within 6 weeks.", "duration"),
        ("We answer within 4 working hours.", "duration"),
        ("The desk opens at 8:00.", "time"),
        ("The contract starts on 1 March 2027.", "date"),
        ("The contract starts in March 2027.", "date"),
        ("The contract starts on 2027-03-01.", "date"),
        ("Signed on 01/03/2027.", "date"),
        ("We have served Beta since 2019.", "date"),
        ("We support 150 users.", "quantity"),
        ("We resolve 70% of calls first time.", "percentage"),
        ("We resolve 70 percent of calls first time.", "percentage"),
        ("We resolve 99.9 per cent of calls.", "percentage"),
    ],
)
def test_the_number_guard_catches_numbers_outside_inputs(text, kind):
    found = find_numbers(text)

    assert found, text
    assert found[0].kind == kind


@pytest.mark.parametrize(
    "text",
    [
        "The fee is {{< input price_per_seat >}}.",
        "See @sec-a1000004 and @tbl-sla for details.",
        "## Service desk {#sec-a1000004-desk}",
        "1. First step\n2. Second step",
        "Alpha holds ISO 27001 and ISO/IEC 20000-1 certificates.",
        "Priority P1 and P2 issues go to the on-call engineer.",
        '{{< gap "The number of sites is not in company evidence" >}}',
        "![Diagram](assets/img-7014de5140d83787.png)",
        "[Policy](https://example.com/policy-2024)",
    ],
)
def test_the_number_guard_allows_inputs_ids_list_markers_and_standards(text):
    assert find_numbers(text) == []


def test_a_number_outside_an_input_makes_the_section_fail():
    section = draft("We support 150 users from day one.")

    problems = problems_for(section)

    assert any("150" in p and "input" in p for p in problems)
