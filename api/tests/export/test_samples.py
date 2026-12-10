"""The sample documents in seed/documents look exactly like what the version store writes,
pass the format check and render to Word and PDF with their own template."""

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import pytest

from app.config import REPO_ROOT
from app.documents import layout
from app.export import quarto, runner, templates
from quorum_engine import format_check

SAMPLES_DIR = REPO_ROOT / "seed" / "documents"
SAMPLES = ["alpha-tender", "alpha-proposal"]
TEMPLATES = REPO_ROOT / "templates"
DRAFT = quarto.Stamp(state="draft", version="draft v1", version_id="v-1", sha="d" * 40)

try:
    RUNNER = runner.LocalRunner(runner.find_quarto())
except runner.RenderFailed:
    RUNNER = None


def sample(name: str) -> dict[str, bytes]:
    return quarto.read_folder(SAMPLES_DIR / name)


def template_ref(files: dict[str, bytes]) -> str:
    match = re.search(rb"^  template: (\S+)$", files[layout.DOCUMENT_FILE], re.MULTILINE)
    assert match, "document.qmd names no template"
    return match.group(1).decode()


@pytest.mark.parametrize("name", SAMPLES)
def test_sample_is_laid_out_like_the_version_store_writes_it(name: str):
    files = sample(name)
    document = files[layout.DOCUMENT_FILE]
    order = layout.section_order(document)

    assert layout.with_order(document, order) == document  # include lines exactly as M2
    assert (
        files["_quarto.yml"]
        == layout.starter_files(title="x", document_type="x", template_ref="x")["_quarto.yml"]
    )
    sections = {path for path in files if path.startswith("sections/")}
    assert sections == {layout.section_path(key) for key in order}
    for key in order:
        heading_id = "{#sec-" + key.removeprefix("s-") + "}"
        assert files[layout.section_path(key)].decode().splitlines()[0].endswith(heading_id)


@pytest.mark.parametrize("name", SAMPLES)
def test_sample_pictures_are_named_by_their_content(name: str):
    pictures = {path: data for path, data in sample(name).items() if path.startswith("assets/")}

    assert pictures
    for path, data in pictures.items():
        assert path.startswith(f"assets/img-{hashlib.sha256(data).hexdigest()[:16]}.")


@pytest.mark.parametrize("name", SAMPLES)
def test_sample_has_one_supplied_and_one_missing_input(name: str):
    files = sample(name)
    sources = [
        files[layout.section_path(key)] for key in layout.section_order(files["document.qmd"])
    ]
    inputs = json.loads(files[layout.INPUTS_FILE])

    assert layout.input_keys(sources) == set(inputs)
    values = [entry.get("value") for entry in inputs.values()]
    assert any(values) and not all(values)
    assert all(re.fullmatch(layout.INPUT_KEY_PATTERN, key) for key in inputs)


@pytest.mark.parametrize("name", SAMPLES)
def test_sample_passes_the_format_check(name: str, pandoc: Path):
    files = sample(name)
    sections = [
        format_check.Section(key, files[layout.section_path(key)].decode())
        for key in layout.section_order(files[layout.DOCUMENT_FILE])
    ]
    assets = {path.removeprefix("assets/") for path in files if path.startswith("assets/")}

    assert format_check.check(sections, assets=assets, pandoc=pandoc) == []


@pytest.mark.skipif(RUNNER is None, reason="Quarto not installed")
@pytest.mark.parametrize("to", ["docx", "pdf"])
@pytest.mark.parametrize("name", SAMPLES)
def test_sample_renders_with_its_own_template(name: str, to: str):
    files = sample(name)
    template = templates.load(TEMPLATES, template_ref(files))

    output = quarto.render(
        files,
        to=to,
        stamp=DRAFT,
        template_files=templates.files(template),
        extensions_dir=TEMPLATES / "_extensions",
        runner=RUNNER,
    )

    if to == "pdf":
        assert output.startswith(b"%PDF")
        return
    text = zipfile.ZipFile(io.BytesIO(output)).read("word/document.xml").decode()
    assert "MISSING:" in text and "INPUT NEEDED:" in text
    assert "?@" not in text  # every cross-reference resolved
