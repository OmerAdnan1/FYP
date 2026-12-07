"""The sample documents in seed/documents follow the document layout (module contract §4).

Other modules (version store, rendering, compare) use these samples as test input, so
they must look exactly like a document the version store writes.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from quorum_engine.templates import TEMPLATE_REF

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "seed" / "documents"
SAMPLES = ["alpha-tender", "alpha-proposal"]

INCLUDE_LINE = re.compile(r"\{\{< include sections/(s-[0-9a-f]{8})\.qmd >\}\}")
SECTION_HEADING = re.compile(r"## .+ \{#sec-([0-9a-f]{8})\}")
ASSET_NAME = re.compile(r"img-([0-9a-f]{16})\.(png|jpg|gif)")
IMAGE_LINK = re.compile(r"!\[[^\]]*\]\(\.\./assets/([^)]+)\)")
SHORTCODE = re.compile(r"\{\{<\s*([a-z]+)")
INPUT_SHORTCODE = re.compile(r"\{\{< input ([a-z][a-z0-9_]{0,63}) >\}\}")
INPUT_KEY = re.compile(r"[a-z][a-z0-9_]{0,63}")
SLUG = re.compile(r"[a-z][a-z0-9_]{0,63}")


def front_matter_value(document: str, key: str) -> str:
    match = re.search(rf"^\s*{key}: \"?([^\"\n]+)\"?$", document, re.MULTILINE)
    assert match, f"front matter has no {key}"
    return match.group(1)


def section_sources(folder: Path) -> dict[str, str]:
    return {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted((folder / "sections").glob("*.qmd"))
    }


@pytest.fixture(params=SAMPLES)
def sample(request: pytest.FixtureRequest) -> Path:
    return SAMPLES_DIR / request.param


def test_sample_has_every_layout_file(sample: Path) -> None:
    for name in ["document.qmd", "_quarto.yml", "data/inputs.json"]:
        assert (sample / name).is_file(), name
    assert any((sample / "sections").glob("*.qmd"))
    assert any((sample / "assets").iterdir())


def test_quarto_settings_keep_code_execution_off(sample: Path) -> None:
    settings = (sample / "_quarto.yml").read_text(encoding="utf-8")

    assert "execute:\n  enabled: false" in settings


def test_front_matter_names_a_document_type_and_template(sample: Path) -> None:
    document = (sample / "document.qmd").read_text(encoding="utf-8")

    assert document.startswith("---\n")
    assert SLUG.fullmatch(front_matter_value(document, "document_type"))
    assert TEMPLATE_REF.fullmatch(front_matter_value(document, "template"))


def test_include_lines_match_the_section_files(sample: Path) -> None:
    document = (sample / "document.qmd").read_text(encoding="utf-8")
    included = INCLUDE_LINE.findall(document)

    assert included, "no include lines"
    assert len(included) == len(set(included)), "a section is included twice"
    assert sorted(included) == sorted(section_sources(sample))


def test_each_section_starts_with_a_heading_carrying_its_key(sample: Path) -> None:
    for key, source in section_sources(sample).items():
        first_line = source.splitlines()[0]
        match = SECTION_HEADING.fullmatch(first_line)
        assert match, f"{key}: first line is not '## Title {{#sec-…}}'"
        assert match.group(1) == key.removeprefix("s-")


def test_asset_names_are_their_content_hash(sample: Path) -> None:
    for asset in (sample / "assets").iterdir():
        match = ASSET_NAME.fullmatch(asset.name)
        assert match, f"bad asset name {asset.name}"
        assert hashlib.sha256(asset.read_bytes()).hexdigest()[:16] == match.group(1)


def test_every_picture_exists_and_every_asset_is_used(sample: Path) -> None:
    used = {
        name for source in section_sources(sample).values() for name in IMAGE_LINK.findall(source)
    }
    stored = {asset.name for asset in (sample / "assets").iterdir()}

    assert used == stored


def test_only_allowed_shortcodes_are_used(sample: Path) -> None:
    for key, source in section_sources(sample).items():
        names = set(SHORTCODE.findall(source))
        assert names <= {"gap", "input", "pagebreak"}, f"{key}: {names}"


def test_inputs_have_one_supplied_and_one_missing_value(sample: Path) -> None:
    inputs = json.loads((sample / "data" / "inputs.json").read_text(encoding="utf-8"))
    used = {
        key
        for source in section_sources(sample).values()
        for key in INPUT_SHORTCODE.findall(source)
    }

    assert all(INPUT_KEY.fullmatch(key) for key in inputs)
    supplied = {key for key, entry in inputs.items() if entry.get("value")}
    for key in supplied:
        assert {"value", "unit", "source_note", "supplied_by", "supplied_at"} <= set(inputs[key])
    assert supplied & used, "no input with a value is used"
    assert used - supplied, "no input is left missing"


def test_samples_together_use_every_allowed_feature() -> None:
    text = "\n".join(
        source for name in SAMPLES for source in section_sources(SAMPLES_DIR / name).values()
    )
    features = {
        "level-3 heading": "\n### ",
        "level-4 heading": "\n#### ",
        "bullet list": "\n- ",
        "numbered list": "\n1. ",
        "bold": "**",
        "block quote": "\n> ",
        "footnote": "[^",
        "equation": "$$ {#eq-",
        "pipe table caption": "{#tbl-",
        "grid table": "\n+---",
        "figure": "{#fig-",
        "https link": "](https://",
        "mailto link": "](mailto:",
        "anchor link": "](#sec-",
        "display code block": "\n```json",
        "section cross-ref": "@sec-",
        "figure cross-ref": "@fig-",
        "table cross-ref": "@tbl-",
        "equation cross-ref": "@eq-",
        "gap": "{{< gap ",
        "input": "{{< input ",
        "page break": "{{< pagebreak >}}",
    }
    for callout in ["note", "tip", "warning", "important", "caution"]:
        features[f"{callout} callout"] = f"::: {{.callout-{callout}}}"

    missing = [name for name, marker in features.items() if marker not in text]
    assert missing == []
