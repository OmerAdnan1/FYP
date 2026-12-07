from pathlib import Path

import pytest

from quorum_engine import templates
from quorum_engine.templates import BadTemplateRef, UnknownTemplate


def make_template(root: Path, name: str, version: int, title: str) -> Path:
    folder = root / name / f"v{version}"
    folder.mkdir(parents=True)
    (folder / "template.toml").write_text(f'title = "{title}"\n', encoding="utf-8")
    (folder / "_extension.yml").write_text(f"title: {title}\n", encoding="utf-8")
    return folder


@pytest.fixture
def templates_dir(tmp_path: Path) -> Path:
    root = tmp_path / "templates"
    quorum = root / "_extensions" / "quorum"
    quorum.mkdir(parents=True)
    (quorum / "_extension.yml").write_text("title: Quorum\n", encoding="utf-8")
    make_template(root, "starter", 1, "Starter")
    make_template(root, "alpha-tender", 1, "Alpha tender")
    make_template(root, "alpha-tender", 2, "Alpha tender")
    return root


def test_list_templates_returns_every_version_sorted(templates_dir: Path) -> None:
    found = templates.list_templates(templates_dir)

    assert [t.template_id for t in found] == ["alpha-tender@v1", "alpha-tender@v2", "starter@v1"]
    assert found[0].name == "alpha-tender"
    assert found[0].version == 1
    assert found[0].title == "Alpha tender"


def test_list_templates_skips_folders_that_are_not_templates(templates_dir: Path) -> None:
    (templates_dir / "notes").mkdir()
    (templates_dir / "starter" / "draft-ideas").mkdir()
    (templates_dir / "starter" / "v2").mkdir()  # no template.toml

    ids = [t.template_id for t in templates.list_templates(templates_dir)]

    assert ids == ["alpha-tender@v1", "alpha-tender@v2", "starter@v1"]


def test_get_template_finds_the_exact_version(templates_dir: Path) -> None:
    template = templates.get_template(templates_dir, "alpha-tender@v2")

    assert template.version == 2
    assert template.path == templates_dir / "alpha-tender" / "v2"


@pytest.mark.parametrize(
    "bad_ref",
    ["../x@v1", "Alpha@v1", "x@v0", "x@1", "x", "", "x@v1/../..", "x@v1\n", "_extensions@v1"],
)
def test_get_template_rejects_malformed_refs(templates_dir: Path, bad_ref: str) -> None:
    with pytest.raises(BadTemplateRef):
        templates.get_template(templates_dir, bad_ref)


def test_get_template_rejects_unknown_template(templates_dir: Path) -> None:
    with pytest.raises(UnknownTemplate):
        templates.get_template(templates_dir, "beta-report@v1")
    with pytest.raises(UnknownTemplate):
        templates.get_template(templates_dir, "starter@v9")


def test_install_template_copies_both_extensions_into_the_render_dir(
    templates_dir: Path, tmp_path: Path
) -> None:
    render_dir = tmp_path / "render"
    render_dir.mkdir()

    format_name = templates.install_template(templates_dir, "alpha-tender@v2", render_dir)

    assert format_name == "alpha-tender"
    assert (render_dir / "_extensions" / "quorum" / "_extension.yml").is_file()
    assert (render_dir / "_extensions" / "alpha-tender" / "_extension.yml").is_file()


def test_install_template_leaves_the_templates_folder_unchanged(
    templates_dir: Path, tmp_path: Path
) -> None:
    before = sorted(p.relative_to(templates_dir) for p in templates_dir.rglob("*"))
    render_dir = tmp_path / "render"
    render_dir.mkdir()

    templates.install_template(templates_dir, "starter@v1", render_dir)

    after = sorted(p.relative_to(templates_dir) for p in templates_dir.rglob("*"))
    assert after == before
