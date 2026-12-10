import pytest

from quorum_engine.drafting.splice import SpliceError, body_of, find_passage, splice

SECTION = "## Onboarding {#sec-a1b2c3d4}\n\nWe send laptops early. Staff meet a buddy.\n"


def test_find_passage_returns_the_selected_text():
    start = SECTION.index("We send")
    end = SECTION.index(" Staff")
    assert find_passage(SECTION, start, end) == "We send laptops early."


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (0, 10),  # inside the heading
        (5, len(SECTION)),  # starts in the heading
        (10, 10),  # empty
        (20, 5),  # backwards
        (-1, 5),
        (40, len(SECTION) + 5),  # past the end
    ],
)
def test_find_passage_refuses_ranges_outside_the_body(start, end):
    with pytest.raises(SpliceError):
        find_passage(SECTION, start, end)


def test_find_passage_refuses_blank_text():
    blank = "## T {#sec-a1b2c3d4}\n\n   \nWords.\n"
    with pytest.raises(SpliceError):
        find_passage(blank, blank.index("\n\n") + 1, blank.index("Words"))


def test_body_of_drops_the_heading_and_outer_blank_lines():
    assert body_of(SECTION) == "We send laptops early. Staff meet a buddy."


def test_splice_replaces_the_passage_in_the_body():
    result = splice(SECTION, "We send laptops early.", "Laptops are sent before day one.")
    assert result == (
        "## Onboarding {#sec-a1b2c3d4}\n\nLaptops are sent before day one. Staff meet a buddy.\n"
    )


def test_splice_of_the_whole_body_keeps_the_heading():
    result = splice(SECTION, body_of(SECTION), "New text.")
    assert result == "## Onboarding {#sec-a1b2c3d4}\n\nNew text.\n"


def test_splice_refuses_text_that_is_not_there():
    with pytest.raises(SpliceError):
        splice(SECTION, "Not in the section.", "x")


def test_splice_refuses_text_found_twice():
    twice = "## T {#sec-a1b2c3d4}\n\nYes. Yes.\n"
    with pytest.raises(SpliceError):
        splice(twice, "Yes.", "No.")


def test_splice_never_touches_the_heading():
    with pytest.raises(SpliceError):
        splice(SECTION, "Onboarding", "Other")
