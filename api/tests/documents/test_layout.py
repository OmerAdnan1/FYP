import json

import pytest

from app.config import REPO_ROOT
from app.documents import layout


def test_starter_files_have_the_spec_layout():
    files = layout.starter_files(
        title='Response to "Beta" RFP', document_type="tender_response", template_ref="starter@v1"
    )

    keys = layout.section_order(files["document.qmd"])
    assert len(keys) == 1
    assert set(files) == {
        "document.qmd",
        "_quarto.yml",
        "data/inputs.json",
        f"sections/{keys[0]}.qmd",
    }
    assert json.loads(files["data/inputs.json"]) == {}
    assert b"enabled: false" in files["_quarto.yml"]  # code never executes
    assert b"template: starter@v1" in files["document.qmd"]
    # The title is quoted safely in the front matter.
    assert b'title: "Response to \\"Beta\\" RFP"' in files["document.qmd"]


def test_section_order_reads_the_include_lines_in_order():
    document = (
        b"---\ntitle: x\n---\n\n"
        b"{{< include sections/s-0000000b.qmd >}}\n\n"
        b"{{< include sections/s-0000000a.qmd >}}\n"
    )

    assert layout.section_order(document) == ["s-0000000b", "s-0000000a"]


def test_with_order_keeps_the_front_matter_and_rewrites_the_includes():
    files = layout.starter_files(title="Doc", document_type="proposal", template_ref="starter@v1")
    document = files["document.qmd"]

    updated = layout.with_order(document, ["s-0000000a", "s-0000000b"])

    assert updated.split(b"---")[1] == document.split(b"---")[1]
    assert layout.section_order(updated) == ["s-0000000a", "s-0000000b"]


def test_new_section_gets_a_unique_key_and_a_heading_with_an_id():
    key, source = layout.new_section("Onboarding timeline")

    assert layout.is_section_key(key)
    assert source == f"## Onboarding timeline {{#sec-{key.removeprefix('s-')}}}\n".encode()
    assert layout.new_section("Other")[0] != key


@pytest.mark.parametrize(
    ("source", "title"),
    [
        (b"## Onboarding timeline {#sec-abc}\n\nText", "Onboarding timeline"),
        (b"Intro text\n\n### Team\n", "Team"),
        (b"No heading here", "Untitled section"),
    ],
)
def test_section_title_is_the_first_heading(source: bytes, title: str):
    assert layout.section_title(source) == title


@pytest.mark.parametrize("key", ["s-1234abcd", "s-00000000"])
def test_valid_section_keys(key: str):
    assert layout.is_section_key(key)


@pytest.mark.parametrize("key", ["", "s-XYZ", "../s-1234abcd", "s-1234abcd.qmd", "sec-1234abcd"])
def test_invalid_section_keys(key: str):
    assert not layout.is_section_key(key)


@pytest.mark.parametrize("bad_type", ["", "Tender Response", "../x", "a" * 65])
def test_document_type_must_be_a_simple_slug(bad_type: str):
    with pytest.raises(ValueError):
        layout.starter_files(title="Doc", document_type=bad_type, template_ref="starter@v1")


def test_count_gaps_counts_gap_shortcodes():
    sections = [b'Text {{< gap "No ISO certificate" >}}', b'{{< gap "a" >}} {{<gap "b">}}', b"ok"]

    assert layout.count_gaps(sections) == 3


SEED_DOCUMENTS = sorted((REPO_ROOT / "seed" / "documents").glob("*/document.qmd"))


@pytest.mark.parametrize("path", SEED_DOCUMENTS, ids=lambda path: path.parent.name)
def test_the_samples_are_the_shape_quorum_writes(path):
    assert layout.document_problems(path.read_bytes()) == []


def test_a_new_document_is_the_shape_quorum_writes():
    files = layout.starter_files(
        title="Bid: {{ not a shortcode }}", document_type="tender_response", template_ref="x@v1"
    )

    assert layout.document_problems(files["document.qmd"]) == []


@pytest.mark.parametrize(
    "document",
    [
        b"no front matter\n",
        b"---\ntitle: x\n",  # never closed
        b"---\ntitle: x\nfilters:\n  - evil.lua\n---\n",
        b"---\ntitle: x\nformat:\n  docx:\n    include-in-header: /etc/passwd\n---\n",
        b'---\ntitle: "{{< env DATABASE_URL >}}"\n---\n',
        b"---\ntitle: x\n---\n\n{{< include sections/s-1a2b3c4d.qmd >}}\n\nSome text\n",
        b"---\ntitle: x\n---\n\n{{< include ../outside.qmd >}}\n",
    ],
    ids=[
        "no front matter",
        "unclosed front matter",
        "filters",
        "format settings",
        "shortcode in title",
        "text in the body",
        "outside include",
    ],
)
def test_other_document_files_are_refused(document: bytes):
    assert layout.document_problems(document) != []
