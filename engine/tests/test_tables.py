"""Tables: reading them from Pandoc's tree and comparing two versions cell by cell."""

import pytest

from quorum_engine import format_check
from quorum_engine.sequences import common_pairs
from quorum_engine.tables import CellChange, Table, compare_tables, tables_in

try:
    PANDOC = format_check.find_pandoc()
except format_check.PandocUnavailable:
    PANDOC = None

needs_pandoc = pytest.mark.skipif(PANDOC is None, reason="Pandoc not installed (install Quarto)")

PLAN = Table(
    id="tbl-plan",
    caption="Onboarding plan",
    header=["Phase", "Weeks"],
    rows=[["Discover", "1"], ["Set up", "2"], ["Train", "2"], ["Go live", "1"]],
)


def with_rows(table: Table, rows: list[list[str]], **changes) -> Table:
    return Table(**{**table.__dict__, "rows": rows, **changes})


@needs_pandoc
def test_tables_are_read_with_id_caption_header_and_rows():
    source = (
        "Intro.\n\n"
        "| Phase    | Weeks |\n|----------|------:|\n| Set **up** | 2 |\n| Go live | 1 |\n\n"
        ": Onboarding plan {#tbl-plan}\n\n"
        "::: {.callout-note}\n| A |\n|---|\n| x |\n:::\n"
    )

    first, second = tables_in(format_check.to_ast(PANDOC, source))

    assert first == Table(
        "tbl-plan", "Onboarding plan", ["Phase", "Weeks"], [["Set up", "2"], ["Go live", "1"]]
    )
    assert (second.id, second.header, second.rows) == (None, ["A"], [["x"]])


def test_the_same_tables_have_no_changes():
    assert compare_tables([PLAN], [PLAN]) == []


def test_a_changed_cell_is_reported_with_its_place():
    rows = [["Discover", "1"], ["Set up", "3"], ["Train", "2"], ["Go live", "1"]]

    (change,) = compare_tables([PLAN], [with_rows(PLAN, rows)])

    assert change.status == "changed"
    assert change.cells == [CellChange(row=2, column=2, before="2", after="3")]
    assert change.rows_added == [] and change.rows_removed == []


def test_added_and_removed_rows():
    rows = [["Discover", "1"], ["Train", "2"], ["Go live", "1"], ["Support", "4"]]

    (change,) = compare_tables([PLAN], [with_rows(PLAN, rows)])

    assert change.rows_removed == [["Set up", "2"]]
    assert change.rows_added == [["Support", "4"]]
    assert change.cells == []


def test_a_header_change_is_row_zero():
    renamed = Table(PLAN.id, PLAN.caption, ["Phase", "Weeks (approx.)"], PLAN.rows)

    (change,) = compare_tables([PLAN], [renamed])

    assert change.cells == [CellChange(0, 2, "Weeks", "Weeks (approx.)")]


def test_tables_are_matched_by_id_then_by_place():
    other = Table(None, "", ["A"], [["x"]])
    other_changed = Table(None, "", ["A"], [["y"]])
    budget = Table("tbl-budget", "Budget", ["Item"], [["Seats"]])

    changes = compare_tables([other, PLAN], [PLAN, budget, other_changed])

    assert [(c.id, c.status) for c in changes] == [("tbl-budget", "added"), (None, "changed")]


def test_a_removed_table():
    (change,) = compare_tables([PLAN], [])

    assert (change.status, change.rows_removed) == ("removed", PLAN.rows)


def test_common_pairs_keeps_the_longest_shared_order():
    assert common_pairs("abcd", "acbd") in ([(0, 0), (1, 2), (3, 3)], [(0, 0), (2, 1), (3, 3)])
    assert common_pairs([], ["a"]) == []
