"""Render the sample documents with real Quarto. Skipped when Quarto isn't installed."""

import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from quorum_engine import rendering

REPO = Path(__file__).resolve().parents[2]
TEMPLATES = REPO / "templates"
SAMPLES = REPO / "seed" / "documents"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
TEMPLATE_IDS = ["starter@v1", "alpha-tender@v1"]

try:
    QUARTO = rendering.find_quarto(os.environ.get("QUARTO_PATH"))
except rendering.QuartoUnavailable:
    if os.environ.get("CI") == "true":
        raise  # CI installs Quarto; a missing one must fail the run, not skip it
    pytest.skip("Quarto is not installed", allow_module_level=True)


def render(document: Path, out: Path, **options: object) -> Path:
    settings: dict[str, object] = {
        "templates_dir": TEMPLATES,
        "template_id": "starter@v1",
        "status": "draft",
        "output_format": "docx",
        "out_dir": out,
        "quarto": QUARTO,
    }
    settings.update(options)
    return rendering.render_document(document, **settings)  # type: ignore[arg-type]


def docx_text(path: Path) -> str:
    result = subprocess.run(
        [QUARTO, "pandoc", str(path), "-t", "plain", "--wrap=none"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=60,
    )
    # Quarto joins "Figure" and its number with a non-breaking space.
    return result.stdout.replace("\xa0", " ")


def docx_part(path: Path, name: str) -> str:
    with zipfile.ZipFile(path) as docx:
        return docx.read(name).decode("utf-8")


@pytest.fixture
def tender(tmp_path: Path) -> Path:
    """A copy of the tender sample that a test may change."""
    copy = tmp_path / "alpha-tender"
    shutil.copytree(SAMPLES / "alpha-tender", copy)
    return copy


def test_docx_shows_gaps_supplied_inputs_and_missing_inputs(tmp_path: Path) -> None:
    text = docx_text(render(SAMPLES / "alpha-tender", tmp_path))

    assert "MISSING: ISO 27001 certificate not found in company memory" in text
    assert "1200 PKR per seat per month" in text
    assert "Source: Pricing sheet approved by finance, Nov 2026" in text
    assert "INPUT NEEDED: go_live_date" in text


def test_docx_uses_the_quorum_styles(tmp_path: Path) -> None:
    document = docx_part(render(SAMPLES / "alpha-tender", tmp_path), "word/document.xml")

    assert '<w:pStyle w:val="QuorumGap"' in document
    assert '<w:rStyle w:val="QuorumInputNeeded"' in document


def test_pictures_and_cross_references_survive_rendering(tmp_path: Path) -> None:
    output = render(SAMPLES / "alpha-tender", tmp_path)

    with zipfile.ZipFile(output) as docx:
        assert any(name.startswith("word/media/") for name in docx.namelist())
    text = docx_text(output)
    assert "Figure 1" in text and "Table 1" in text and "Equation 1" in text
    assert "?@" not in text  # an unresolved cross-reference


def test_input_values_are_printed_literally_never_as_markup(tender: Path, tmp_path: Path) -> None:
    hostile = "**x** #set page(fill: red) ] <b>hi</b> {{< pagebreak >}}"
    inputs = tender / "data" / "inputs.json"
    inputs.write_text(
        inputs.read_text(encoding="utf-8").replace(
            '"1200"', '"' + hostile.replace('"', '\\"') + '"'
        ),
        encoding="utf-8",
    )

    docx = render(tender, tmp_path / "docx")
    pdf = render(tender, tmp_path / "pdf", output_format="pdf")

    assert hostile in docx_text(docx)
    assert pdf.stat().st_size > 0  # Typst would fail or change the page if the value ran as code


def test_unknown_or_invalid_input_keys_and_broken_inputs_file_ask_for_input(
    tender: Path, tmp_path: Path
) -> None:
    section = tender / "sections" / "s-4e1b8d27.qmd"
    section.write_text(
        section.read_text(encoding="utf-8")
        + "\nUnknown: {{< input not_in_file >}}. Bad: {{< input Bad-Key >}}.\n",
        encoding="utf-8",
    )
    text = docx_text(render(tender, tmp_path / "a"))
    assert "INPUT NEEDED: not_in_file" in text
    assert "INPUT NEEDED: invalid key" in text

    (tender / "data" / "inputs.json").write_text("{ not json", encoding="utf-8")
    text = docx_text(render(tender, tmp_path / "b"))
    assert "INPUT NEEDED: price_per_seat" in text


def test_docx_prints_version_and_commit_when_given(tmp_path: Path) -> None:
    output = render(SAMPLES / "alpha-tender", tmp_path, version_label="v2", commit_sha=COMMIT)

    assert f"Version v2 · {COMMIT}" in docx_text(output)


@pytest.mark.parametrize("template", TEMPLATE_IDS)
def test_draft_docx_has_the_watermark_and_approved_does_not(template: str, tmp_path: Path) -> None:
    draft = render(SAMPLES / "alpha-tender", tmp_path / "d", template_id=template, status="draft")
    approved = render(
        SAMPLES / "alpha-tender", tmp_path / "a", template_id=template, status="approved"
    )

    assert "DRAFT, NOT APPROVED" in docx_part(draft, "word/header1.xml")
    assert "DRAFT, NOT APPROVED" not in docx_part(approved, "word/header1.xml")


def test_alpha_docx_carries_the_company_header(tmp_path: Path) -> None:
    output = render(SAMPLES / "alpha-proposal", tmp_path, template_id="alpha-tender@v1")

    assert "Alpha Ltd" in docx_part(output, "word/header1.xml")


@pytest.mark.parametrize("status", ["draft", "approved"])
@pytest.mark.parametrize("sample", ["alpha-tender", "alpha-proposal"])
@pytest.mark.parametrize("template", TEMPLATE_IDS)
def test_samples_render_to_pdf(template: str, sample: str, status: str, tmp_path: Path) -> None:
    output = render(
        SAMPLES / sample, tmp_path, template_id=template, output_format="pdf", status=status
    )

    assert output.read_bytes().startswith(b"%PDF")


def test_rendering_never_changes_the_source_folder(tender: Path, tmp_path: Path) -> None:
    before = {p: p.read_bytes() for p in tender.rglob("*") if p.is_file()}

    render(tender, tmp_path / "out")

    after = {p: p.read_bytes() for p in tender.rglob("*") if p.is_file()}
    assert after == before


def test_settings_and_extensions_inside_the_document_are_ignored(
    tender: Path, tmp_path: Path
) -> None:
    # A stored document must not be able to turn on filters or code (rule 6).
    (tender / "evil.lua").write_text('error("document filter ran")', encoding="utf-8")
    (tender / "_quarto.yml").write_text(
        "project:\n  type: default\nexecute:\n  enabled: true\nfilters:\n  - evil.lua\n",
        encoding="utf-8",
    )
    evil_extension = tender / "_extensions" / "evil"
    evil_extension.mkdir(parents=True)
    (evil_extension / "_extension.yml").write_text("title: Evil\n", encoding="utf-8")

    output = render(tender, tmp_path / "out")

    assert output.is_file()
