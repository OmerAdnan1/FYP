"""Rendering with Quarto: the example document gives Word and PDF with gaps and inputs."""

import io
import os
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader

from app.config import REPO_ROOT
from app.documents import layout
from app.export import quarto, templates
from app.export.quarto import RenderFailed
from quorum_engine import format_check

EXAMPLE = REPO_ROOT / "seed" / "documents" / "alpha-tender"
EXTENSIONS = REPO_ROOT / "templates" / "_extensions"

try:
    QUARTO = quarto.find_quarto()
except RenderFailed:
    QUARTO = None

needs_quarto = pytest.mark.skipif(QUARTO is None, reason="Quarto not installed")


DRAFT_ID = "11111111-1111-4111-8111-111111111111"
DRAFT = quarto.Stamp(state="draft", version="draft v1", version_id=DRAFT_ID, sha="a" * 40)
APPROVED_ID = "22222222-2222-4222-8222-222222222222"
APPROVED = quarto.Stamp(state="approved", version="v2", version_id=APPROVED_ID, sha="b" * 40)


TEMPLATES = REPO_ROOT / "templates"


def render(
    files: dict[str, bytes],
    to: str,
    stamp: quarto.Stamp = DRAFT,
    template: str = "alpha-tender@v1",
) -> bytes:
    return quarto.render(
        files,
        to=to,
        stamp=stamp,
        template_files=templates.files(templates.load(TEMPLATES, template)),
        extensions_dir=EXTENSIONS,
        quarto=QUARTO,
    )


def word_text(docx: bytes) -> str:
    return zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode()


def first_page_text(pdf: bytes) -> str:
    return PdfReader(io.BytesIO(pdf)).pages[0].extract_text()


def test_the_example_passes_the_format_check(pandoc):
    files = quarto.read_folder(EXAMPLE)
    sections = [
        format_check.Section(key, files[layout.section_path(key)].decode())
        for key in layout.section_order(files[layout.DOCUMENT_FILE])
    ]
    assets = {name.removeprefix("assets/") for name in files if name.startswith("assets/")}

    assert format_check.check(sections, assets=assets, pandoc=pandoc) == []


@needs_quarto
def test_the_example_renders_to_word_with_gaps_inputs_and_the_picture():
    docx = render(quarto.read_folder(EXAMPLE), "docx")

    text = word_text(docx)
    assert "MISSING:" in text
    assert "ISO 27001 certificate not found" in text
    assert "INPUT NEEDED:" in text and "setup_fee" in text
    assert "1,200 PKR" in text
    assert any(n.startswith("word/media/") for n in zipfile.ZipFile(io.BytesIO(docx)).namelist())


@needs_quarto
def test_the_example_renders_to_pdf():
    assert render(quarto.read_folder(EXAMPLE), "pdf").startswith(b"%PDF")


@needs_quarto
def test_code_never_runs_during_a_render(tmp_path: Path):
    # The format check refuses code cells; rendering must be safe even if one got through.
    marker = tmp_path / "code-ran.txt"
    files = quarto.read_folder(EXAMPLE)
    intro = layout.section_path(layout.section_order(files[layout.DOCUMENT_FILE])[0])
    files[intro] += f"\n```{{python}}\nopen(r'{marker}', 'w').write('ran')\n```\n".encode()

    render(files, "docx")

    assert not marker.exists()


@pytest.mark.parametrize(
    "name",
    [
        "../outside.qmd",
        "/etc/passwd",
        r"a\b.qmd",
        "_extensions/evil/_extension.yml",
        "_template/page.typ",
    ],
)
def test_unsafe_or_reserved_paths_are_refused(name: str):
    with pytest.raises(ValueError):
        quarto.render(
            {name: b"x"},
            to="docx",
            stamp=DRAFT,
            template_files={},
            extensions_dir=EXTENSIONS,
            quarto=Path("unused"),
        )


def test_unknown_format_is_refused():
    with pytest.raises(ValueError):
        quarto.render(
            {},
            to="html",
            stamp=DRAFT,
            template_files={},
            extensions_dir=EXTENSIONS,
            quarto=Path("unused"),
        )


def test_missing_quarto_is_reported(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(quarto.shutil, "which", lambda name: None)
    monkeypatch.setattr(quarto, "_WINDOWS_QUARTO", tmp_path / "none.exe")

    with pytest.raises(RenderFailed):
        quarto.find_quarto(tmp_path / "also-none")


def test_a_failing_quarto_is_reported_without_document_text(tmp_path: Path):
    with pytest.raises(RenderFailed) as error:
        quarto.render(
            {"document.qmd": b"secret text"},
            to="docx",
            stamp=DRAFT,
            template_files={},
            extensions_dir=EXTENSIONS,
            quarto=tmp_path / "not-a-program",
        )

    assert "secret" not in str(error.value)


@needs_quarto
def test_a_new_document_from_the_starter_layout_renders():
    files = layout.starter_files(
        title="Bid for Beta", document_type="tender_response", template_ref="starter@v1"
    )

    assert render(files, "pdf", template="starter@v1").startswith(b"%PDF")
    assert render(files, "docx", template="starter@v1").startswith(b"PK")


@needs_quarto
def test_a_draft_is_stamped_draft_and_carries_its_sha():
    text = word_text(render(quarto.read_folder(EXAMPLE), "docx"))

    assert "DRAFT, NOT APPROVED" in text
    assert "Commit " + "a" * 40 in text


@needs_quarto
def test_an_approved_version_has_no_draft_stamp():
    text = word_text(render(quarto.read_folder(EXAMPLE), "docx", APPROVED))

    assert "DRAFT" not in text
    assert "Version v2 · Approved · Commit " + "b" * 40 in text


@needs_quarto
@pytest.mark.parametrize("stamp", [DRAFT, APPROVED], ids=["draft", "approved"])
def test_the_word_title_page_names_the_version_and_its_id(stamp: quarto.Stamp):
    text = word_text(render(quarto.read_folder(EXAMPLE), "docx", stamp))

    title_line = f"Version {stamp.version} · ID {stamp.version_id}"
    assert title_line in text
    # Above the first section, so it sits on the title page, not only at the end.
    assert text.index(title_line) < text.index("Our understanding")


@needs_quarto
@pytest.mark.parametrize("stamp", [DRAFT, APPROVED], ids=["draft", "approved"])
def test_the_pdf_first_page_names_the_version_and_its_id(stamp: quarto.Stamp):
    text = first_page_text(render(quarto.read_folder(EXAMPLE), "pdf", stamp))

    assert f"Version {stamp.version}" in text
    assert stamp.version_id in text


@needs_quarto
def test_a_document_cannot_turn_code_execution_back_on(tmp_path: Path):
    marker = tmp_path / "code-ran.txt"
    files = quarto.read_folder(EXAMPLE)
    files["_quarto.yml"] = b"execute:\n  enabled: true\n"
    intro = layout.section_path(layout.section_order(files[layout.DOCUMENT_FILE])[0])
    files[intro] += f"\n```{{python}}\nopen(r'{marker}', 'w').write('ran')\n```\n".encode()

    render(files, "docx")

    assert not marker.exists()


def test_quarto_runs_offline_without_the_servers_secrets(monkeypatch, tmp_path: Path):
    """No network: proxies point at a closed local port. No secrets: only the variables a
    render needs are passed on."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://secret")
    monkeypatch.setenv("HTTPS_PROXY", "http://real-proxy.example:8080")
    seen = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs["env"])  # writes no output file, so render() then fails

    monkeypatch.setattr(quarto.subprocess, "run", fake_run)
    extensions = tmp_path / "_extensions"
    extensions.mkdir()

    with pytest.raises(RenderFailed):
        quarto.render(
            {"document.qmd": b"# Hi\n"},
            to="pdf",
            stamp=DRAFT,
            template_files={},
            extensions_dir=extensions,
            quarto=tmp_path / "quarto",
        )

    assert "DATABASE_URL" not in seen
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        assert seen[name] == quarto.NO_NETWORK_PROXY
    assert seen["PATH"] == os.environ["PATH"]  # Quarto still finds its own tools


@needs_quarto
def test_a_superseded_version_says_so():
    superseded = quarto.Stamp(state="superseded", version="v1", version_id="v-1", sha="c" * 40)

    text = word_text(render(quarto.read_folder(EXAMPLE), "docx", superseded))

    assert "SUPERSEDED" in text
    assert "DRAFT" not in text
