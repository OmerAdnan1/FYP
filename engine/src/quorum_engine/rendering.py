"""Render a document folder to DOCX or PDF with a company template.

The folder has the document layout from the module contract (§4): document.qmd,
sections/, data/inputs.json and assets/. Rendering happens in a temporary copy, so the
source folder never changes. Only the document's content is copied; the renderer writes
its own `_quarto.yml`, so nothing stored in a document can turn on code, filters or
extensions (report rule 6).

The draft watermark is fail-safe: it is left out only when `status` is "approved".
"""

import logging
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from quorum_engine.templates import install_template

logger = logging.getLogger(__name__)

QUARTO_TIMEOUT_SECONDS = 300
STATUSES = {"draft", "approved"}
# output format -> (Quarto writer, file extension)
FORMATS = {"docx": ("docx", "docx"), "pdf": ("typst", "pdf")}
VERSION_LABEL = re.compile(r"v[1-9][0-9]*")
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
# The parts of a document that are content. Anything else in the folder is ignored.
CONTENT = ["document.qmd", "sections", "data", "assets"]


class QuartoUnavailable(Exception):
    """Quarto isn't installed, or the configured path doesn't exist."""


class RenderError(Exception):
    """Quarto could not produce the file.

    The message never contains document text. `details` keeps Quarto's own output for a
    developer at their desk; never log it (report rule 8).
    """

    def __init__(self, message: str, details: str = "") -> None:
        super().__init__(message)
        self.details = details


def find_quarto(configured: str | None = None) -> str:
    """The Quarto command: the configured path if given, else the one on PATH."""
    if configured:
        if Path(configured).is_file():
            return configured
        raise QuartoUnavailable(f"configured Quarto not found: {configured}")
    found = shutil.which("quarto")
    if found is None:
        raise QuartoUnavailable("quarto is not on PATH")
    return found


def render_document(
    document_dir: Path,
    *,
    templates_dir: Path,
    template_id: str,
    status: str,
    output_format: str,
    out_dir: Path,
    version_label: str | None = None,
    commit_sha: str | None = None,
    quarto: str = "quarto",
    timeout: float = QUARTO_TIMEOUT_SECONDS,
) -> Path:
    """Render `document_dir` and return the path of the file written into `out_dir`."""
    check_options(status, output_format, version_label, commit_sha)
    writer, extension = FORMATS[output_format]

    with tempfile.TemporaryDirectory(prefix="quorum-render-") as temp:
        render_dir = Path(temp) / "document"
        copy_content(document_dir, render_dir)
        format_name = install_template(templates_dir, template_id, render_dir)
        write_project_settings(render_dir, format_name, status=status, output_format=output_format)

        command = [quarto, "render", "document.qmd", "--to", f"{format_name}-{writer}"]
        command += ["-M", f"quorum-status:{status}"]
        if version_label:
            command += ["-M", f"quorum-version:{version_label}"]
        if commit_sha:
            command += ["-M", f"quorum-commit:{commit_sha}"]
        run_quarto(command, render_dir, timeout, template_id)

        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f"{document_dir.name}-{status}.{extension}"
        shutil.copyfile(render_dir / f"document.{extension}", target)
    return target


def check_options(
    status: str, output_format: str, version_label: str | None, commit_sha: str | None
) -> None:
    if status not in STATUSES:
        raise ValueError(f"status must be one of {sorted(STATUSES)}")
    if output_format not in FORMATS:
        raise ValueError(f"output_format must be one of {sorted(FORMATS)}")
    # These two end up inside the Typst page template, so allow nothing but the exact shape.
    if version_label is not None and not VERSION_LABEL.fullmatch(version_label):
        raise ValueError("version_label must look like v1, v2, ...")
    if commit_sha is not None and not COMMIT_SHA.fullmatch(commit_sha):
        raise ValueError("commit_sha must be 40 lowercase hex characters")


def copy_content(document_dir: Path, render_dir: Path) -> None:
    render_dir.mkdir()
    for name in CONTENT:
        source = document_dir / name
        if source.is_dir():
            shutil.copytree(source, render_dir / name)
        elif source.is_file():
            shutil.copyfile(source, render_dir / name)
    if not (render_dir / "document.qmd").is_file():
        raise RenderError("the document folder has no document.qmd")


def write_project_settings(
    render_dir: Path, format_name: str, *, status: str, output_format: str
) -> None:
    settings = [
        "project:",
        "  type: default",
        "execute:",
        "  enabled: false",
        "filters:",
        "  - quorum",
    ]
    if output_format == "docx" and status != "approved":
        # Word can't switch a watermark from metadata, so drafts use the watermarked reference doc.
        draft_reference = f"_extensions/{format_name}/reference-draft.docx"
        if not (render_dir / draft_reference).is_file():
            raise RenderError(f"template {format_name} has no reference-draft.docx")
        settings += ["format:", f"  {format_name}-docx:", f"    reference-doc: {draft_reference}"]
    (render_dir / "_quarto.yml").write_text("\n".join(settings) + "\n", encoding="utf-8")


def run_quarto(command: list[str], render_dir: Path, timeout: float, template_id: str) -> None:
    started = time.monotonic()
    try:
        result = subprocess.run(
            command,
            cwd=render_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as error:
        raise RenderError(f"Quarto not found: {command[0]}") from error
    except subprocess.TimeoutExpired as error:
        logger.warning("render timed out template=%s after=%ss", template_id, timeout)
        raise RenderError(f"render timed out after {timeout} seconds") from error

    seconds = round(time.monotonic() - started, 1)
    if result.returncode != 0:
        logger.warning("render failed template=%s code=%s", template_id, result.returncode)
        raise RenderError(f"Quarto exited with code {result.returncode}", details=result.stderr)
    logger.info("rendered template=%s seconds=%s", template_id, seconds)
