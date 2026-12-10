from quorum_engine.requirements.document import Line
from quorum_engine.requirements.segment import segment


def test_shared_lead_in_applies_to_each_item_and_stops_at_next_paragraph() -> None:
    lines = [
        Line("The bidder shall provide:", 1),
        Line("(a) a service desk", 1),
        Line("(b) an escalation policy", 2),
        Line("Support hours are defined separately.", 2),
    ]
    [section] = segment(lines)
    assert [block.lead_in for block in section.blocks] == [
        "",
        "The bidder shall provide:",
        "The bidder shall provide:",
        "",
    ]
    assert section.blocks[2].text == "(b) an escalation policy"
    assert section.blocks[2].page == 2


def test_numbered_heading_and_wrapped_clause_keep_their_source() -> None:
    sections = segment(
        [
            Line("4 Scope", 2, size=14, bold=True),
            Line("4.2 The supplier shall", 2, size=10),
            Line("operate a service desk.", 2, size=10),
            Line("5 Evaluation", 3, size=14, bold=True),
            Line("Scores are weighted.", 3, size=10),
        ]
    )
    assert [section.heading for section in sections] == ["4 Scope", "5 Evaluation"]
    block = sections[0].blocks[-1]
    assert (block.text, block.clause, block.page) == (
        "4.2 The supplier shall operate a service desk.",
        "4.2",
        2,
    )
    assert sections[1].blocks[-1].clause == "5"
