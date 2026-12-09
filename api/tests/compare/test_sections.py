"""Comparing two versions' sections: added, removed, moved, renamed and edited."""

from app.compare.sections import compare
from app.documents import layout


def files(*sections: tuple[str, str]) -> dict[str, bytes]:
    """Document files with these (key, source) sections, in this order."""
    document = layout.with_order(b"---\ntitle: x\n---\n", [key for key, _ in sections])
    result = {layout.DOCUMENT_FILE: document}
    for key, source in sections:
        result[layout.section_path(key)] = source.encode()
    return result


A = ("s-0000000a", "## Intro\n\nHello.\n")
B = ("s-0000000b", "## Plan\n\nSix weeks.\n")
C = ("s-0000000c", "## Team\n\nFour people.\n")


def by_key(changes) -> dict:
    return {change.key: change for change in changes}


def test_the_same_sections_are_unchanged_without_their_text():
    changes = compare(files(A, B), files(A, B))

    assert [(c.key, c.status, c.moved) for c in changes] == [
        ("s-0000000a", "unchanged", False),
        ("s-0000000b", "unchanged", False),
    ]
    assert changes[0].before is None and changes[0].after is None
    assert changes[0].title_after == "Intro"


def test_an_edited_section_carries_both_texts():
    edited = ("s-0000000b", "## Plan\n\nEight weeks.\n")

    change = by_key(compare(files(A, B), files(A, edited)))["s-0000000b"]

    assert change.status == "edited"
    assert change.before == B[1] and change.after == edited[1]
    assert not change.renamed


def test_a_renamed_section_is_edited_and_renamed():
    renamed = ("s-0000000b", "## Delivery plan\n\nSix weeks.\n")

    change = by_key(compare(files(A, B), files(A, renamed)))["s-0000000b"]

    assert (change.status, change.renamed) == ("edited", True)
    assert (change.title_before, change.title_after) == ("Plan", "Delivery plan")


def test_added_and_removed_sections():
    changes = by_key(compare(files(A, B), files(A, C)))

    assert changes["s-0000000b"].status == "removed"
    assert changes["s-0000000b"].before == B[1] and changes["s-0000000b"].after is None
    assert changes["s-0000000c"].status == "added"
    assert changes["s-0000000c"].after == C[1] and changes["s-0000000c"].before is None


def test_a_removed_section_is_listed_where_it_was():
    changes = compare(files(A, B, C), files(A, C))

    assert [c.key for c in changes] == ["s-0000000a", "s-0000000b", "s-0000000c"]


def test_a_removed_first_section_stays_first():
    changes = compare(files(A, B), files(B))

    assert [(c.key, c.status) for c in changes] == [
        ("s-0000000a", "removed"),
        ("s-0000000b", "unchanged"),
    ]


def test_only_the_section_that_changed_place_is_moved():
    # C jumped to the front; A and B kept their order.
    changes = by_key(compare(files(A, B, C), files(C, A, B)))

    assert changes["s-0000000c"].moved
    assert not changes["s-0000000a"].moved and not changes["s-0000000b"].moved
    assert changes["s-0000000c"].status == "unchanged"  # moved, text the same


def test_the_list_follows_the_newer_order():
    changes = compare(files(A, B, C), files(C, B, A))

    assert [c.key for c in changes] == ["s-0000000c", "s-0000000b", "s-0000000a"]
    assert sum(c.moved for c in changes) == 2  # one stays put: two moved
