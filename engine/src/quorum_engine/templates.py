"""Company templates: find them by ref and copy them into a render folder.

A template lives in `templates/<name>/v<N>/` and is a Quarto format extension named
`<name>`. A published version folder is never edited; a change is a new `v<N+1>`
folder, so a document that records `alpha-tender@v1` always renders the same way.
Every template also needs the shared `templates/_extensions/quorum/` extension
(the `gap` and `input` shortcodes).
"""

import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path

# The ref comes from a database row, but it still becomes a path, so check it first.
TEMPLATE_REF = re.compile(r"(?P<name>[a-z][a-z0-9-]{0,63})@v(?P<version>[1-9][0-9]*)")
NAME = re.compile(r"[a-z][a-z0-9-]{0,63}")
VERSION_FOLDER = re.compile(r"v([1-9][0-9]*)")
SHARED_EXTENSION = "quorum"


class TemplateError(Exception):
    """A template ref or template folder is not usable."""


class BadTemplateRef(TemplateError):
    """The ref doesn't look like `<name>@v<N>`."""


class UnknownTemplate(TemplateError):
    """No template folder exists for a well-formed ref."""


@dataclass(frozen=True)
class Template:
    template_id: str  # "alpha-tender@v1"
    name: str  # "alpha-tender", also the Quarto format name prefix
    title: str  # shown to people, from template.toml
    version: int
    path: Path  # templates/<name>/v<N>


def list_templates(templates_dir: Path) -> list[Template]:
    """Every template version under `templates_dir`, sorted by name then version."""
    found = []
    for name_dir in templates_dir.iterdir():
        if not name_dir.is_dir() or not NAME.fullmatch(name_dir.name):
            continue
        for version_dir in name_dir.iterdir():
            match = VERSION_FOLDER.fullmatch(version_dir.name)
            if match and (version_dir / "template.toml").is_file():
                found.append(_load(version_dir, name_dir.name, int(match.group(1))))
    return sorted(found, key=lambda t: (t.name, t.version))


def get_template(templates_dir: Path, template_id: str) -> Template:
    match = TEMPLATE_REF.fullmatch(template_id)
    if match is None:
        raise BadTemplateRef(f"not a template ref (expected <name>@v<N>): {template_id!r}")
    name, version = match.group("name"), int(match.group("version"))
    folder = templates_dir / name / f"v{version}"
    if not (folder / "template.toml").is_file():
        raise UnknownTemplate(f"unknown template: {template_id}")
    return _load(folder, name, version)


def install_template(templates_dir: Path, template_id: str, render_dir: Path) -> str:
    """Copy the shared extension and the template into `render_dir/_extensions`.

    Returns the format name prefix: render with `--to <prefix>-docx` or `<prefix>-typst`.
    """
    template = get_template(templates_dir, template_id)
    extensions = render_dir / "_extensions"
    shutil.copytree(templates_dir / "_extensions" / SHARED_EXTENSION, extensions / SHARED_EXTENSION)
    shutil.copytree(template.path, extensions / template.name)
    return template.name


def _load(folder: Path, name: str, version: int) -> Template:
    with (folder / "template.toml").open("rb") as file:
        settings = tomllib.load(file)
    title = settings.get("title")
    if not isinstance(title, str) or not title:
        raise TemplateError(f"{name}@v{version}: template.toml needs a title")
    return Template(
        template_id=f"{name}@v{version}",
        name=name,
        title=title,
        version=version,
        path=folder,
    )
