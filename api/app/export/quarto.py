"""Render a document's files to Word or PDF with the Quarto CLI.

The files are written to a fresh temporary folder together with Quorum's Quarto extension
(the `gap` and `input` shortcodes and the stamp filter) in `_extensions/` and the company
template in `_template/`, and `quarto render` runs there. Quorum writes `_quarto.yml`
itself, replacing the document's copy, so a document can never change render settings:
code execution stays off, the template applies and the stamp always runs. Only bytes come
back; the folder is deleted afterwards.

Run it by hand on a folder (from `api/`):

    uv run python -m app.export.quarto ../seed/documents/alpha-tender --to pdf
        --template alpha-tender@v1 -o tender.pdf      (all on one line)
"""

import argparse
import hashlib
import io
import json
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from app.config import get_settings
from app.export import runner as runners
from app.export import template_build, templates
from app.export.runner import Limits, RenderFailed, Runner

FORMATS = {"docx": ("docx", "docx"), "pdf": ("typst", "pdf")}  # ours → (Quarto's, extension)
_RESERVED_FOLDERS = ("_extensions", "_template")  # only Quorum puts files here
# Bump by hand when a change to this file changes what an export looks like (for example
# `_project_file` or the stamp). It is part of the renderer version, so cached files with
# the old look are rendered again (ADR-0009).
RENDER_CODE_VERSION = 2  # 2: Word watermark on every page


@dataclass(frozen=True)
class Stamp:
    """What the export says about itself: its state (as a watermark), which version it is
    (number and ID, on the title page) and its commit SHA."""

    state: str  # the version's state: draft, submitted, approved, returned, superseded
    version: str  # "v2", or "draft v3"
    version_id: str  # the version's UUID, so a file can be traced to exactly one version
    sha: str

    @property
    def watermark(self) -> str:
        """Text across every page; empty for the one approved version."""
        if self.state == "approved":
            return ""
        if self.state == "superseded":
            return "SUPERSEDED"
        return "DRAFT, NOT APPROVED"

    @property
    def status(self) -> str:
        return self.state.capitalize()


def render(
    files: dict[str, bytes],
    *,
    to: str,
    stamp: Stamp,
    template_files: dict[str, bytes],
    extensions_dir: Path,
    runner: Runner,
    limits: Limits | None = None,
) -> bytes:
    """Render `document.qmd` from `files` (path → bytes) with a template's files (see
    `templates.files`) and return the output file. Raises RenderFailed with a code:
    render_timeout, render_failed, render_output_invalid, render_too_large."""
    if to not in FORMATS:
        raise ValueError(f"unknown format: {to}")
    limits = limits or Limits()
    quarto_format, extension = FORMATS[to]
    if stamp.watermark and "reference.docx" in template_files:
        # Word gets the watermark on every page from the header of its reference document.
        watermarked = template_build.with_watermark(
            template_files["reference.docx"], stamp.watermark
        )
        template_files = {**template_files, "reference.docx": watermarked}
    with tempfile.TemporaryDirectory(prefix="quorum-render-") as temp:
        folder = Path(temp)
        _write_files(folder, files)
        for name, data in template_files.items():
            target = folder / "_template" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        project = _project_file(stamp, set(template_files))
        (folder / "_quarto.yml").write_text(project, encoding="utf-8")
        shutil.copytree(extensions_dir, folder / "_extensions")
        args = ["render", "document.qmd", "--to", quarto_format, "--no-execute"]
        result = runner.run(folder, args, limits)
        if result.timed_out:
            raise RenderFailed("render_timeout", "Quarto timed out")
        if result.exit_code != 0:
            raise RenderFailed("render_failed", f"Quarto failed with exit code {result.exit_code}")
        output = folder / f"document.{extension}"
        if not output.is_file():
            raise RenderFailed("render_failed", "Quarto produced no output file")
        data = output.read_bytes()
    validate(to, data, max_mb=limits.max_output_mb)
    return data


def renderer_version(quarto_version: str, extensions_dir: Path) -> str:
    """What rendered a file, as part of the cache key: like `q1.11.9-x3fa21c0d-r1`.

    Quarto's version, a hash of Quorum's extension files (the shortcodes and the stamp) and
    RENDER_CODE_VERSION. Template versions are not in it: a template ref never changes.
    """
    digest = hashlib.sha256()
    for path in sorted(extensions_dir.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(extensions_dir).as_posix().encode() + b"\0")
            digest.update(path.read_bytes() + b"\0")
    return f"q{quarto_version}-x{digest.hexdigest()[:8]}-r{RENDER_CODE_VERSION}"


def validate(to: str, data: bytes, *, max_mb: int) -> None:
    """Refuse a file that is not a whole PDF or Word file, or is too big, so a broken
    download is never stored or offered. A shallow check on purpose: standard library only.
    Raises RenderFailed: render_output_invalid or render_too_large (neither is retried:
    the same input gives the same output)."""
    if len(data) > max_mb * 1024 * 1024:
        raise RenderFailed("render_too_large", f"{len(data)} bytes, limit {max_mb} MB")
    if to == "pdf":
        # A PDF starts with its header and ends with %%EOF (maybe followed by a newline).
        whole = data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:]
        if not whole:
            raise RenderFailed("render_output_invalid", "not a complete PDF")
        return
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts = set(archive.namelist())
    except zipfile.BadZipFile as error:
        raise RenderFailed("render_output_invalid", "not a zip file") from error
    if not {"[Content_Types].xml", "word/document.xml"} <= parts:
        raise RenderFailed("render_output_invalid", "not a Word document")


def read_folder(folder: Path) -> dict[str, bytes]:
    """All files under a folder, keyed by their path relative to it (forward slashes)."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def _project_file(stamp: Stamp, template_names: set[str]) -> str:
    # json.dumps gives double-quoted strings that are also valid YAML.
    lines = [
        "project:",
        "  type: default",
        "execute:",
        "  enabled: false",
        "filters:",
        "  - quorum",
        "format:",
        "  docx:",
    ]
    if "reference.docx" in template_names:
        lines.append("    reference-doc: _template/reference.docx")
    lines += ["  typst:", "    papersize: a4"]
    if any(name.startswith("fonts/") for name in template_names):
        # The template's own open fonts, so the PDF looks the same on every machine.
        lines += ["    font-paths:", "      - _template/fonts"]
    if "page.typ" in template_names:
        lines += ["    template-partials:", "      - _template/page.typ"]
    if "_brand.yml" in template_names:
        lines.append("brand: _template/_brand.yml")
    lines += [
        "quorum-render:",
        f"  watermark: {json.dumps(stamp.watermark)}",
        f"  status: {json.dumps(stamp.status)}",
        f"  version: {json.dumps(stamp.version)}",
        f"  version-id: {json.dumps(stamp.version_id)}",
        f"  sha: {json.dumps(stamp.sha)}",
    ]
    return "\n".join(lines) + "\n"


def _write_files(folder: Path, files: dict[str, bytes]) -> None:
    for name, data in files.items():
        parts = PurePosixPath(name).parts
        # The files come from Git through git_store, which already refuses these; this
        # keeps the renderer safe on its own too.
        if not parts or name.startswith("/") or "\\" in name or ".." in parts:
            raise ValueError(f"unsafe file path: {name!r}")
        if parts[0] in _RESERVED_FOLDERS:
            raise ValueError("a document may not bring its own extensions or template")
        target = folder.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a Quorum document folder.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--to", choices=sorted(FORMATS), default="pdf")
    parser.add_argument("--template", default=templates.STARTER, help="like alpha-tender@v1")
    parser.add_argument("-o", "--output", type=Path)
    arguments = parser.parse_args()

    settings = get_settings()
    template = templates.load(settings.templates_dir, arguments.template)
    data = render(
        read_folder(arguments.folder),
        to=arguments.to,
        stamp=Stamp(
            state="draft", version="example", version_id="not a version", sha="not a version"
        ),
        template_files=templates.files(template),
        extensions_dir=settings.templates_dir / "_extensions",
        runner=runners.from_settings(settings),
    )
    output = arguments.output or Path(f"{arguments.folder.name}.{FORMATS[arguments.to][1]}")
    output.write_bytes(data)
    print(f"wrote {output} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
