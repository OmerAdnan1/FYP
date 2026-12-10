"""Company templates: how a document looks in Word and PDF (spec section 9).

A template is a folder `templates/<name>/v<N>/`, referred to as `<name>@v<N>`
(for example `alpha-tender@v1`). A released version never changes: a new look is a new
version, so a document always renders the way it did when it was approved.

    template.json      who owns it, which document types use it, and its look
    _brand.yml         colours and fonts for PDF (Typst)   } built from template.json by
    reference.docx     styles, header and footer for Word  } `app.export.template_build`
    page.typ           optional: page layout for PDF (a Quarto Typst partial)
    logo.svg           optional: used by page.typ

A template with `"organization_id": null` (the starter) can be used by any organization.

Typst files (`page.typ`) may only read the template's own files, as `_template/<name>`:
no `@preview` packages and no plugins (`typst_problems`, checked by `template_build` and
by a test over every template). Renders are offline, so a package would fail there.
"""

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

STARTER = "starter@v1"
TEMPLATE_FILE = "template.json"
_REF_PATTERN = re.compile(r"([a-z][a-z0-9-]{0,40})@v([1-9][0-9]{0,3})")
# A Typst package import, like `#import "@preview/cetz:0.3.4"`.
_PACKAGE = re.compile(r'"(@[a-z][a-z0-9-]*/[^"]*)"')
# Functions and keywords that read a file, with the path they are given.
_FILE_READ = re.compile(
    r'\b(?:image|read|json|csv|yaml|toml|xml|cbor|bibliography)\(\s*"([^"]*)"'
    r'|#?\b(?:include|import)\s+"([^"]*)"'
)
_PLUGIN = re.compile(r"\bplugin\s*\(")


class TemplateNotFound(Exception):
    """The reference is malformed or no such template version exists."""


@dataclass(frozen=True)
class Template:
    ref: str
    folder: Path
    organization_id: uuid.UUID | None
    document_types: tuple[str, ...]

    def usable_by(self, org_id: uuid.UUID) -> bool:
        return self.organization_id is None or self.organization_id == org_id


def load(templates_dir: Path, ref: str) -> Template:
    match = _REF_PATTERN.fullmatch(ref)
    if match is None:
        raise TemplateNotFound(ref)
    name, number = match.groups()
    folder = templates_dir / name / f"v{number}"
    try:
        info = json.loads((folder / TEMPLATE_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise TemplateNotFound(ref) from error
    owner = info.get("organization_id")
    return Template(
        ref=ref,
        folder=folder,
        organization_id=uuid.UUID(owner) if owner else None,
        document_types=tuple(info.get("document_types", [])),
    )


def pick(templates_dir: Path, org_id: uuid.UUID, document_type: str) -> str:
    """The newest version of the organization's own template for this document type,
    else the starter."""
    best: tuple[int, str] | None = None
    for info_file in sorted(templates_dir.glob(f"*/v*/{TEMPLATE_FILE}")):
        ref = f"{info_file.parent.parent.name}@{info_file.parent.name}"
        try:
            template = load(templates_dir, ref)
        except TemplateNotFound:
            continue  # a folder whose name isn't a valid reference
        if template.organization_id != org_id or document_type not in template.document_types:
            continue
        number = int(info_file.parent.name.removeprefix("v"))
        if best is None or number > best[0]:
            best = (number, ref)
    return best[1] if best else STARTER


def files(template: Template) -> dict[str, bytes]:
    """The template's files (except template.json), keyed by name inside the folder."""
    return {
        path.relative_to(template.folder).as_posix(): path.read_bytes()
        for path in sorted(template.folder.rglob("*"))
        if path.is_file() and path.name != TEMPLATE_FILE
    }


def typst_problems(folder: Path) -> list[str]:
    """Why the template's Typst files could reach outside the template, or [] if they
    don't (R3-07). Renders are offline and Quarto pastes `page.typ` into the document, so
    a template may only read its own files, as `_template/<name>`: no packages (they are
    downloaded), no WebAssembly plugins (code), no other paths.
    """
    problems = []
    for path in sorted(folder.rglob("*.typ")):
        name = path.relative_to(folder).as_posix()
        text = path.read_text(encoding="utf-8")
        for package in _PACKAGE.findall(text):
            problems.append(
                f'{name}: imports the package "{package}"; copy what you need into the '
                "template folder instead (renders are offline)"
            )
        if _PLUGIN.search(text):
            problems.append(f"{name}: loads a plugin, which runs code; templates may not")
        for match in _FILE_READ.finditer(text):
            target = match.group(1) or match.group(2)
            if target.startswith("@"):
                continue  # a package, reported above
            if not target.startswith("_template/") or ".." in target.split("/"):
                problems.append(
                    f'{name}: reads "{target}"; a template may only read its own files, '
                    'as "_template/<name>"'
                )
    return problems
