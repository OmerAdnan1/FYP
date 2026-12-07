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
"""

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

STARTER = "starter@v1"
TEMPLATE_FILE = "template.json"
_REF_PATTERN = re.compile(r"([a-z][a-z0-9-]{0,40})@v([1-9][0-9]{0,3})")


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
