"""Rendering with Quarto: the example document gives Word and PDF with gaps and inputs."""

import io
import re
import shutil
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader

from app.config import REPO_ROOT
from app.documents import layout
from app.export import quarto, runner, templates
from app.export.runner import Limits, RenderFailed, RunResult
from quorum_engine import format_check

EXAMPLE = REPO_ROOT / "seed" / "documents" / "alpha-tender"
EXTENSIONS = REPO_ROOT / "templates" / "_extensions"

try:
    RUNNER = runner.LocalRunner(runner.find_quarto())
except RenderFailed:
    RUNNER = None

needs_quarto = pytest.mark.skipif(RUNNER is None, reason="Quarto not installed")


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
        runner=RUNNER,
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
            runner=FakeRunner(RunResult(0, False, 0)),
        )


def test_unknown_format_is_refused():
    with pytest.raises(ValueError):
        quarto.render(
            {},
            to="html",
            stamp=DRAFT,
            template_files={},
            extensions_dir=EXTENSIONS,
            runner=FakeRunner(RunResult(0, False, 0)),
        )


class FakeRunner:
    """Stands in for Quarto: records what it was asked and returns a fixed result."""

    name = "fake"

    def __init__(self, result: RunResult):
        self.result = result
        self.calls = []

    def run(self, folder: Path, args: list[str], limits: Limits) -> RunResult:
        self.calls.append((args, limits))
        return self.result


@pytest.mark.parametrize(
    ("result", "code"),
    [
        (RunResult(exit_code=1, timed_out=False, duration_ms=5), "render_failed"),
        (RunResult(exit_code=-9, timed_out=True, duration_ms=180_000), "render_timeout"),
        (RunResult(exit_code=0, timed_out=False, duration_ms=5), "render_failed"),  # no file
    ],
    ids=["non-zero exit", "timeout", "no output file"],
)
def test_a_failing_quarto_gives_a_code_and_no_document_text(result: RunResult, code: str):
    with pytest.raises(RenderFailed) as error:
        quarto.render(
            {"document.qmd": b"secret text"},
            to="docx",
            stamp=DRAFT,
            template_files={},
            extensions_dir=EXTENSIONS,
            runner=FakeRunner(result),
        )

    assert error.value.code == code
    assert "secret" not in str(error.value)


def test_the_runner_gets_the_render_command_and_the_limits():
    fake = FakeRunner(RunResult(exit_code=1, timed_out=False, duration_ms=5))

    with pytest.raises(RenderFailed):
        quarto.render(
            {"document.qmd": b"# Hi"},
            to="pdf",
            stamp=DRAFT,
            template_files={},
            extensions_dir=EXTENSIONS,
            runner=fake,
            limits=Limits(timeout_seconds=7),
        )

    assert fake.calls == [
        (["render", "document.qmd", "--to", "typst", "--no-execute"], Limits(timeout_seconds=7))
    ]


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


@needs_quarto
def test_a_superseded_version_says_so():
    superseded = quarto.Stamp(state="superseded", version="v1", version_id="v-1", sha="c" * 40)

    text = word_text(render(quarto.read_folder(EXAMPLE), "docx", superseded))

    assert "SUPERSEDED" in text
    assert "DRAFT" not in text


def word_header(docx: bytes) -> str:
    return zipfile.ZipFile(io.BytesIO(docx)).read("word/header1.xml").decode()


@needs_quarto
@pytest.mark.parametrize("template", ["alpha-tender@v1", "starter@v1"])
def test_word_carries_the_watermark_on_every_page_unless_approved(template: str):
    files = quarto.read_folder(EXAMPLE)
    superseded = quarto.Stamp(state="superseded", version="v1", version_id="v-1", sha="c" * 40)

    # The header repeats on every page, so the watermark does too.
    assert 'string="DRAFT, NOT APPROVED"' in word_header(render(files, "docx", template=template))
    assert 'string="SUPERSEDED"' in word_header(render(files, "docx", superseded, template))
    assert "<v:shape " not in word_header(render(files, "docx", APPROVED, template))


def docx_bytes(parts: list[str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for part in parts:
            archive.writestr(part, "<x/>")
    return buffer.getvalue()


GOOD_PDF = b"%PDF-1.7\n" + b"x" * 2000 + b"\n%%EOF\n"
GOOD_DOCX = docx_bytes(["[Content_Types].xml", "word/document.xml"])


@pytest.mark.parametrize(("to", "data"), [("pdf", GOOD_PDF), ("docx", GOOD_DOCX)])
def test_a_good_file_passes_validation(to: str, data: bytes):
    quarto.validate(to, data, max_mb=1)


@pytest.mark.parametrize(
    ("to", "data"),
    [
        ("pdf", b""),
        ("pdf", GOOD_PDF[:1000]),  # cut off: no %%EOF at the end
        ("pdf", b"<html>not a pdf</html>\n%%EOF"),
        ("pdf", b"%PDF-1.7\n%%EOF\n" + b"x" * 2000),  # %%EOF not near the end
        ("docx", b"PK not really a zip"),
        ("docx", docx_bytes(["[Content_Types].xml"])),  # no word/document.xml
        ("docx", docx_bytes(["word/document.xml"])),  # no [Content_Types].xml
    ],
    ids=[
        "empty pdf",
        "truncated pdf",
        "not a pdf",
        "pdf with junk after the end",
        "not a zip",
        "docx without document.xml",
        "docx without content types",
    ],
)
def test_a_broken_file_is_refused(to: str, data: bytes):
    with pytest.raises(RenderFailed) as error:
        quarto.validate(to, data, max_mb=1)

    assert error.value.code == "render_output_invalid"


def test_a_file_over_the_size_limit_is_refused():
    big = b"%PDF-1.7\n" + b"x" * (1024 * 1024) + b"\n%%EOF\n"

    with pytest.raises(RenderFailed) as error:
        quarto.validate("pdf", big, max_mb=1)

    assert error.value.code == "render_too_large"


def copy_of_extensions(tmp_path: Path) -> Path:
    folder = tmp_path / "_extensions"
    shutil.copytree(EXTENSIONS, folder)
    return folder


def test_the_renderer_version_names_quarto_the_extension_and_the_code(tmp_path: Path):
    version = quarto.renderer_version("1.11.9", copy_of_extensions(tmp_path))

    assert re.fullmatch(rf"q1\.11\.9-x[0-9a-f]{{8}}-r{quarto.RENDER_CODE_VERSION}", version)


def test_the_renderer_version_is_stable_for_the_same_files(tmp_path: Path):
    extensions = copy_of_extensions(tmp_path)

    assert quarto.renderer_version("1.11.9", extensions) == quarto.renderer_version(
        "1.11.9", extensions
    )


def test_a_change_to_the_extension_or_quarto_changes_the_renderer_version(tmp_path: Path):
    extensions = copy_of_extensions(tmp_path)
    before = quarto.renderer_version("1.11.9", extensions)

    stamp = extensions / "quorum" / "stamp.lua"
    stamp.write_text(stamp.read_text(encoding="utf-8") + "\n-- changed\n", encoding="utf-8")

    assert quarto.renderer_version("1.11.9", extensions) != before
    assert quarto.renderer_version("1.12.0", extensions) != quarto.renderer_version(
        "1.11.9", extensions
    )
