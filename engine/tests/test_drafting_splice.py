import pytest

from quorum_engine.drafting.splice import SpliceError, body_of, splice

SECTION = "## Onboarding {#sec-a1b2c3d4}\n\nWe send laptops early. Staff meet a buddy.\n"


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
