"""Company templates: finding them, who may use them, and their Word and PDF styles."""

import io
import json
import shutil
import uuid
import zipfile
from pathlib import Path

import pytest

from app.auth.seed import ALPHA_ID, BETA_ID
from app.config import REPO_ROOT
from app.export import quarto, runner, template_build, templates

TEMPLATES = REPO_ROOT / "templates"
EXAMPLE = REPO_ROOT / "seed" / "documents" / "alpha-tender"

try:
    RUNNER = runner.LocalRunner(runner.find_quarto())
except runner.RenderFailed:
    RUNNER = None

needs_quarto = pytest.mark.skipif(RUNNER is None, reason="Quarto not installed")


def docx_part(data: bytes, name: str) -> str:
    return zipfile.ZipFile(io.BytesIO(data)).read(name).decode()


def docx_parts(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as docx:
        return {name: docx.read(name) for name in docx.namelist()}


def test_load_reads_owner_and_document_types():
    alpha = templates.load(TEMPLATES, "alpha-tender@v1")

    assert alpha.organization_id == ALPHA_ID
    assert alpha.document_types == ("tender_response",)
    assert alpha.usable_by(ALPHA_ID)
    assert not alpha.usable_by(BETA_ID)


def test_the_starter_is_usable_by_any_organization():
    starter = templates.load(TEMPLATES, templates.STARTER)

    assert starter.usable_by(ALPHA_ID) and starter.usable_by(BETA_ID)


@pytest.mark.parametrize(
    "ref", ["alpha-tender@v9", "../alpha-tender@v1", "alpha-tender", "Alpha@v1", "x@v0", ""]
)
def test_unknown_or_malformed_references_are_refused(ref: str):
    with pytest.raises(templates.TemplateNotFound):
        templates.load(TEMPLATES, ref)


def test_pick_gives_an_organization_its_own_template():
    assert templates.pick(TEMPLATES, ALPHA_ID, "tender_response") == "alpha-tender@v1"
    assert templates.pick(TEMPLATES, ALPHA_ID, "proposal") == templates.STARTER
    assert templates.pick(TEMPLATES, BETA_ID, "tender_response") == templates.STARTER


def test_pick_takes_the_newest_version(tmp_path: Path):
    shutil.copytree(TEMPLATES / "alpha-tender", tmp_path / "alpha-tender")
    shutil.copytree(tmp_path / "alpha-tender" / "v1", tmp_path / "alpha-tender" / "v2")

    assert templates.pick(tmp_path, ALPHA_ID, "tender_response") == "alpha-tender@v2"


def test_template_files_leave_out_template_json():
    names = set(templates.files(templates.load(TEMPLATES, "alpha-tender@v1")))

    fonts = {f"fonts/SourceSans3-{style}.ttf" for style in ["Regular", "It", "Bold", "BoldIt"]}
    assert names == {"_brand.yml", "reference.docx", "page.typ", "logo.svg", "fonts/OFL.md"} | fonts


@pytest.mark.parametrize("name", ["alpha-tender", "starter"])
def test_committed_styles_match_template_json(pandoc, tmp_path: Path, name: str):
    # _brand.yml and reference.docx are built files: nobody edits them by hand.
    folder = tmp_path / name
    shutil.copytree(TEMPLATES / name / "v1", folder)

    template_build.build(folder, pandoc)

    committed = TEMPLATES / name / "v1"
    # Compare the files inside the .docx: zlib compresses the same parts to different bytes
    # on different machines (Windows laptops, Linux CI).
    built_parts = docx_parts(folder / "reference.docx")
    committed_parts = docx_parts(committed / "reference.docx")
    assert built_parts.keys() == committed_parts.keys()
    for part, data in built_parts.items():
        assert data == committed_parts[part], part  # names the part that differs
    # Git may check text files out with CRLF line endings on Windows.
    built_brand = (folder / "_brand.yml").read_text(encoding="utf-8").splitlines()
    assert built_brand == (committed / "_brand.yml").read_text(encoding="utf-8").splitlines()


def test_reference_docx_carries_the_look(pandoc):
    data = (TEMPLATES / "alpha-tender" / "v1" / "reference.docx").read_bytes()

    theme = docx_part(data, "word/theme/theme1.xml")
    assert 'typeface="Source Sans 3"' in theme
    assert 'val="0B5E6B"' in theme
    assert 'w:styleId="QuorumFlag"' in docx_part(data, "word/styles.xml")
    assert "Alpha · Tender response" in docx_part(data, "word/header1.xml")
    assert 'w:w="11906"' in docx_part(data, "word/document.xml")  # A4


@pytest.mark.parametrize(
    "style",
    [
        {"primary": "red"},
        {"primary": '#000000"/><evil/>'},
        {"body_font": "Arial</w:t>"},
        {"heading_font": 'x"\nbrand: evil'},
    ],
)
def test_style_values_are_checked(style: dict):
    good = {
        "primary": "#0B5E6B",
        "secondary": "#C46A12",
        "text": "#1F2933",
        "body_font": "Arial",
        "heading_font": "Georgia",
    }

    with pytest.raises(ValueError):
        template_build._checked_style(good | style)


def test_a_template_without_header_text_still_has_a_header_for_the_watermark(
    pandoc, tmp_path: Path
):
    folder = tmp_path / "plain"
    folder.mkdir()
    info = json.loads((TEMPLATES / "starter" / "v1" / "template.json").read_text("utf-8"))
    (folder / "template.json").write_text(json.dumps(info), encoding="utf-8")

    template_build.build(folder, pandoc)

    header = docx_part((folder / "reference.docx").read_bytes(), "word/header1.xml")
    assert "<w:t" not in header  # no header text
    assert "headerReference" in docx_part(
        (folder / "reference.docx").read_bytes(), "word/document.xml"
    )


@pytest.mark.parametrize("name", ["alpha-tender", "starter"])
def test_with_watermark_puts_the_text_in_the_header_and_keeps_the_rest(name: str):
    reference = (TEMPLATES / name / "v1" / "reference.docx").read_bytes()

    marked = template_build.with_watermark(reference, "DRAFT, NOT APPROVED")

    header = docx_part(marked, "word/header1.xml")
    assert 'string="DRAFT, NOT APPROVED"' in header
    assert header.count("<v:shape ") == 1
    original_header = docx_part(reference, "word/header1.xml")
    assert "DRAFT" not in original_header  # the committed file never carries it
    for part in ["word/styles.xml", "word/document.xml", "word/footer1.xml"]:
        assert docx_part(marked, part) == docx_part(reference, part)


def test_watermark_text_is_escaped():
    reference = (TEMPLATES / "starter" / "v1" / "reference.docx").read_bytes()

    marked = template_build.with_watermark(reference, 'A "B" <C> & D')

    header = docx_part(marked, "word/header1.xml")
    assert 'string="A &quot;B&quot; &lt;C&gt; &amp; D"' in header


@needs_quarto
def test_the_example_renders_in_alpha_style_in_word():
    alpha = templates.load(TEMPLATES, "alpha-tender@v1")

    docx = quarto.render(
        quarto.read_folder(EXAMPLE),
        to="docx",
        stamp=quarto.Stamp(state="approved", version="v1", version_id="v-1", sha="b" * 40),
        template_files=templates.files(alpha),
        extensions_dir=TEMPLATES / "_extensions",
        runner=RUNNER,
    )

    assert "Alpha · Tender response" in docx_part(docx, "word/header1.xml")
    assert 'typeface="Source Sans 3"' in docx_part(docx, "word/theme/theme1.xml")
    assert "QuorumFlag" in docx_part(docx, "word/document.xml")  # INPUT NEEDED is styled


@needs_quarto
def test_the_example_renders_in_alpha_style_as_pdf():
    alpha = templates.load(TEMPLATES, "alpha-tender@v1")

    pdf = quarto.render(
        quarto.read_folder(EXAMPLE),
        to="pdf",
        stamp=quarto.Stamp(state="draft", version="draft v1", version_id="v-1", sha="b" * 40),
        template_files=templates.files(alpha),
        extensions_dir=TEMPLATES / "_extensions",
        runner=RUNNER,
    )

    assert pdf.startswith(b"%PDF")
    assert b"SourceSans3" in pdf  # the template's bundled font, on any machine


def test_an_unknown_owner_id_is_read_as_a_uuid(tmp_path: Path):
    folder = tmp_path / "other" / "v1"
    folder.mkdir(parents=True)
    owner = uuid.uuid4()
    (folder / "template.json").write_text(
        json.dumps({"organization_id": str(owner), "document_types": ["report"]}),
        encoding="utf-8",
    )

    assert templates.load(tmp_path, "other@v1").organization_id == owner
    assert templates.pick(tmp_path, owner, "report") == "other@v1"


TEMPLATE_FOLDERS = sorted(path.parent for path in TEMPLATES.glob("*/v*/template.json"))


@pytest.mark.parametrize(
    "folder", TEMPLATE_FOLDERS, ids=lambda path: f"{path.parent.name}@{path.name}"
)
def test_every_template_uses_only_its_own_files(folder: Path):
    # R3-07: renders are offline, so a template that fetched a package would fail there
    # (and could reach the network where it isn't).
    assert templates.typst_problems(folder) == []


def with_page(tmp_path: Path, typst: str) -> Path:
    folder = tmp_path / "t" / "v1"
    folder.mkdir(parents=True)
    (folder / "page.typ").write_text(typst, encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    "typst",
    [
        '#import "@preview/cetz:0.3.4": canvas',
        '#import "@local/house:1.0.0": *',
        'image("../secret.png")',
        'image("/etc/hostname")',
        'image("_template/../../secret.png")',
        'read("notes.txt")',  # not in the template's folder
        '#include "other.typ"',
        'json("C:/data.json")',
        'plugin("_template/code.wasm")',  # runs WebAssembly: never in a template
    ],
)
def test_a_template_reaching_outside_its_folder_is_refused(tmp_path: Path, typst: str):
    problems = templates.typst_problems(with_page(tmp_path, typst))

    assert problems != []
    assert all(problem.startswith("page.typ: ") for problem in problems)


def test_the_package_message_says_what_to_do(tmp_path: Path):
    folder = with_page(tmp_path, '#import "@preview/cetz:0.3.4": canvas')

    assert templates.typst_problems(folder) == [
        'page.typ: imports the package "@preview/cetz:0.3.4"; copy what you need into the '
        "template folder instead (renders are offline)"
    ]


def test_files_inside_the_template_are_fine(tmp_path: Path):
    folder = with_page(
        tmp_path,
        '#image("_template/logo.svg", height: 1cm)\n#let data = json("_template/data/x.json")',
    )

    assert templates.typst_problems(folder) == []


def test_build_refuses_a_template_that_reaches_outside(tmp_path: Path):
    folder = with_page(tmp_path, '#import "@preview/cetz:0.3.4": canvas')
    (folder / "template.json").write_text(
        json.dumps({"style": {}, "header": None}), encoding="utf-8"
    )

    with pytest.raises(ValueError, match="@preview/cetz"):
        template_build.build(folder, Path("pandoc is not needed to refuse"))

    assert not (folder / "reference.docx").exists()
