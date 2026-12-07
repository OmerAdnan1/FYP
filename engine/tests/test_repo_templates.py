"""The templates in the repo's templates/ folder are complete. No Quarto needed."""

import zipfile
from pathlib import Path

import pytest

from quorum_engine import templates

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
REPO_TEMPLATES = templates.list_templates(TEMPLATES_DIR)


def word_part(path: Path, name: str) -> str:
    with zipfile.ZipFile(path) as docx:
        return docx.read(name).decode("utf-8")


def test_repo_ships_the_starter_and_alpha_templates() -> None:
    assert {"starter@v1", "alpha-tender@v1"} <= {t.template_id for t in REPO_TEMPLATES}


def test_alpha_template_bundles_its_font_and_licence() -> None:
    fonts = TEMPLATES_DIR / "alpha-tender" / "v1" / "fonts"
    for name in ["Regular", "It", "Bold", "BoldIt"]:
        assert (fonts / f"SourceSans3-{name}.ttf").is_file(), name
    assert "SIL Open Font License" in (fonts / "OFL.md").read_text(encoding="utf-8")


def test_shared_extension_has_the_shortcodes_and_filters() -> None:
    folder = TEMPLATES_DIR / "_extensions" / "quorum"
    for name in [
        "gap.lua",
        "input.lua",
        "asset-paths.lua",
        "typst-definitions.lua",
        "fingerprint.lua",
    ]:
        assert (folder / name).is_file(), name


@pytest.mark.parametrize("template", REPO_TEMPLATES, ids=lambda t: t.template_id)
def test_template_has_a_format_extension_and_both_reference_docs(
    template: templates.Template,
) -> None:
    for name in ["_extension.yml", "page.typ", "reference.docx", "reference-draft.docx"]:
        assert (template.path / name).is_file(), name


@pytest.mark.parametrize("template", REPO_TEMPLATES, ids=lambda t: t.template_id)
def test_only_the_draft_reference_doc_has_the_watermark(template: templates.Template) -> None:
    draft = word_part(template.path / "reference-draft.docx", "word/header1.xml")
    final = word_part(template.path / "reference.docx", "word/header1.xml")

    assert "DRAFT, NOT APPROVED" in draft
    assert "DRAFT, NOT APPROVED" not in final


@pytest.mark.parametrize("template", REPO_TEMPLATES, ids=lambda t: t.template_id)
def test_reference_docs_define_the_quorum_styles(template: templates.Template) -> None:
    for name in ["reference.docx", "reference-draft.docx"]:
        styles = word_part(template.path / name, "word/styles.xml")
        for style in ["QuorumGap", "QuorumInputNeeded", "QuorumFingerprint"]:
            assert f'w:styleId="{style}"' in styles, f"{name}: {style}"


@pytest.mark.parametrize("template", REPO_TEMPLATES, ids=lambda t: t.template_id)
def test_typst_page_puts_the_watermark_on_everything_but_approved(
    template: templates.Template,
) -> None:
    page = (template.path / "page.typ").read_text(encoding="utf-8")

    assert '"$quorum-status$" == "approved"' in page
    assert "DRAFT, NOT APPROVED" in page
    assert "@preview/" not in page  # rendering must not need the network
