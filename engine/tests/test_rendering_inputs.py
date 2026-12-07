"""Checks the renderer makes before it runs Quarto. These don't need Quarto installed."""

import subprocess
from pathlib import Path

import pytest

from quorum_engine import rendering
from quorum_engine.rendering import RenderError

REPO = Path(__file__).resolve().parents[2]
TEMPLATES = REPO / "templates"
TENDER = REPO / "seed" / "documents" / "alpha-tender"


def render(tmp_path: Path, **options: object) -> Path:
    settings: dict[str, object] = {
        "templates_dir": TEMPLATES,
        "template_id": "starter@v1",
        "status": "draft",
        "output_format": "docx",
        "out_dir": tmp_path,
        "quarto": "quarto-that-is-never-run",
    }
    settings.update(options)
    return rendering.render_document(TENDER, **settings)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "options",
    [
        {"status": "Approved"},
        {"status": "submitted"},
        {"output_format": "html"},
        {"version_label": "2"},
        {"version_label": "v0"},
        {"version_label": "v1 #evil"},
        {"commit_sha": "abc123"},
        {"commit_sha": "G" * 40},
    ],
)
def test_bad_render_options_are_refused_before_quarto_runs(tmp_path: Path, options: dict) -> None:
    with pytest.raises(ValueError):
        render(tmp_path, **options)


def test_missing_quarto_is_reported(tmp_path: Path) -> None:
    with pytest.raises(RenderError, match="Quarto"):
        render(tmp_path)


def test_a_render_that_takes_too_long_is_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def too_slow(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd="quarto", timeout=1)

    monkeypatch.setattr(rendering.subprocess, "run", too_slow)

    with pytest.raises(RenderError, match="timed out"):
        render(tmp_path, timeout=1)


def test_a_failed_render_is_reported_without_document_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failed(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="secret text")

    monkeypatch.setattr(rendering.subprocess, "run", failed)

    with pytest.raises(RenderError) as error:
        render(tmp_path)
    assert "secret text" not in str(error.value)
    assert error.value.details == "secret text"  # kept for a developer, never logged


def test_find_quarto_refuses_a_missing_configured_path() -> None:
    with pytest.raises(rendering.QuartoUnavailable):
        rendering.find_quarto("C:/no/such/quarto.exe")
