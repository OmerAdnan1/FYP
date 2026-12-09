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
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from app.config import get_settings
from app.export import templates

FORMATS = {"docx": ("docx", "docx"), "pdf": ("typst", "pdf")}  # ours → (Quarto's, extension)
TIMEOUT_SECONDS = 180
_RESERVED_FOLDERS = ("_extensions", "_template")  # only Quorum puts files here
# Port 9 (discard) on this machine: nothing listens, so a connection is refused at once.
NO_NETWORK_PROXY = "http://127.0.0.1:9"
# What Quarto, Deno, Pandoc and Typst need to start on Windows and Linux. Nothing else
# from the server's environment is passed on.
_KEEP_VARIABLES = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "HOME",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMDATA",
    "TEMP",
    "TMP",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "XDG_CACHE_HOME",
    "XDG_DATA_HOME",
)
_WINDOWS_QUARTO = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Quarto/bin/quarto.exe"
)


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


class RenderFailed(Exception):
    """Quarto is missing, timed out or failed. The message holds no document text."""


def find_quarto(configured: Path | None = None) -> Path:
    """The configured Quarto, else the one on PATH, else the Windows install location."""
    candidates = [Path(configured)] if configured else []
    if on_path := shutil.which("quarto"):
        candidates.append(Path(on_path))
    candidates.append(_WINDOWS_QUARTO)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RenderFailed("Quarto not found: install Quarto 1.11.9 or set QUARTO_PATH.")


def render(
    files: dict[str, bytes],
    *,
    to: str,
    stamp: Stamp,
    template_files: dict[str, bytes],
    extensions_dir: Path,
    quarto: Path,
) -> bytes:
    """Render `document.qmd` from `files` (path → bytes) with a template's files (see
    `templates.files`) and return the output file."""
    if to not in FORMATS:
        raise ValueError(f"unknown format: {to}")
    quarto_format, extension = FORMATS[to]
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
        try:
            subprocess.run(
                [str(quarto), "render", "document.qmd", "--to", quarto_format, "--no-execute"],
                cwd=folder,
                env=_offline_environment(),
                capture_output=True,
                timeout=TIMEOUT_SECONDS,
                check=True,
            )
        except subprocess.TimeoutExpired as error:
            raise RenderFailed("Quarto timed out") from error
        except subprocess.CalledProcessError as error:
            raise RenderFailed(f"Quarto failed with exit code {error.returncode}") from error
        except OSError as error:
            raise RenderFailed(f"Quarto could not start: {type(error).__name__}") from error
        output = folder / f"document.{extension}"
        if not output.is_file():
            raise RenderFailed("Quarto produced no output file")
        return output.read_bytes()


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


def _offline_environment() -> dict[str, str]:
    """The environment Quarto runs in: only what it needs to start, so the server's secrets
    (database URL, API keys) never reach it, and every proxy set to a closed local port, so
    a fetch that slips past the format check fails at once instead of reaching the network.
    This is not a sandbox; see docs/plans/modules/rendering-export.md (M3-5)."""
    environment = {name: os.environ[name] for name in _KEEP_VARIABLES if name in os.environ}
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        environment[name] = NO_NETWORK_PROXY
        environment[name.lower()] = NO_NETWORK_PROXY
    return environment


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
        quarto=find_quarto(settings.quarto_path),
    )
    output = arguments.output or Path(f"{arguments.folder.name}.{FORMATS[arguments.to][1]}")
    output.write_bytes(data)
    print(f"wrote {output} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
