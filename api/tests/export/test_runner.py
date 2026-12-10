"""The local runner: Quarto in a process of its own, a time limit that stops the whole
process tree, and no server secrets in its environment. A Python script stands in for
Quarto, so these tests need no Quarto install."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.export import runner
from app.export.runner import Limits, LocalRunner, RenderFailed

# Starts a child that sleeps for a minute, writes the child's pid, then sleeps too.
SPAWNS_A_CHILD = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
open("child.pid", "w").write(str(child.pid))
time.sleep(60)
"""
WRITES_ITS_ENVIRONMENT = """
import json, os
json.dump(dict(os.environ), open("env.json", "w"))
"""
EXITS_WITH_3 = "import sys; sys.exit(3)"


def python_runner() -> LocalRunner:
    # The stand-in "quarto" is Python; the script to run is the first argument.
    return LocalRunner(Path(sys.executable))


def run_script(folder: Path, script: str, limits: Limits | None = None) -> runner.RunResult:
    (folder / "script.py").write_text(script, encoding="utf-8")
    return python_runner().run(folder, ["script.py"], limits or Limits())


def is_running(pid: int) -> bool:
    if os.name == "nt":
        listed = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True
        ).stdout
        return str(pid) in listed
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A killed process can stay a zombie until it is reaped; that is not running.
    state = Path(f"/proc/{pid}/stat")
    return not (state.exists() and state.read_text().split()[2] == "Z")


def test_a_timeout_stops_quarto_and_everything_it_started(tmp_path: Path):
    started = time.monotonic()

    result = run_script(tmp_path, SPAWNS_A_CHILD, Limits(timeout_seconds=3))

    assert result.timed_out
    assert time.monotonic() - started < 3 + 2
    child = int((tmp_path / "child.pid").read_text())
    deadline = time.monotonic() + 2
    while is_running(child) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not is_running(child), "the child Quarto started is still running"


def test_the_exit_code_and_duration_are_reported(tmp_path: Path):
    result = run_script(tmp_path, EXITS_WITH_3)

    assert (result.exit_code, result.timed_out) == (3, False)
    assert result.duration_ms >= 0


def test_quarto_runs_offline_without_the_servers_secrets(monkeypatch, tmp_path: Path):
    """No network: proxies point at a closed local port. No secrets: only the variables a
    render needs are passed on."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://secret")
    monkeypatch.setenv("SESSION_SECRET", "secret")
    monkeypatch.setenv("HTTPS_PROXY", "http://real-proxy.example:8080")

    run_script(tmp_path, WRITES_ITS_ENVIRONMENT)

    seen = {
        name.upper(): value
        for name, value in json.loads((tmp_path / "env.json").read_text()).items()
    }
    assert "DATABASE_URL" not in seen
    assert "SESSION_SECRET" not in seen
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        assert seen[name] == runner.NO_NETWORK_PROXY
    assert "PATH" in seen  # Quarto still finds its own tools


def test_the_version_is_what_quarto_prints(tmp_path: Path):
    # `python --version` prints "Python 3.x.y", standing in for `quarto --version`.
    assert python_runner().version() == f"Python {sys.version.split()[0]}"


def test_a_quarto_that_cannot_say_its_version_is_missing(tmp_path: Path):
    with pytest.raises(RenderFailed) as error:
        LocalRunner(tmp_path / "not-a-program").version()

    assert error.value.code == "quarto_missing"


def test_a_program_that_cannot_start_is_a_render_failure(tmp_path: Path):
    with pytest.raises(RenderFailed) as error:
        LocalRunner(tmp_path / "not-a-program").run(tmp_path, ["render"], Limits())

    assert error.value.code == "render_failed"


def test_missing_quarto_is_reported(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(runner.shutil, "which", lambda name: None)
    monkeypatch.setattr(runner, "_WINDOWS_QUARTO", tmp_path / "none.exe")

    with pytest.raises(RenderFailed) as error:
        runner.find_quarto(tmp_path / "also-none")

    assert error.value.code == "quarto_missing"


def test_from_settings_gives_a_local_runner_with_the_configured_quarto(tmp_path: Path):
    quarto = tmp_path / "quarto.exe"
    quarto.write_text("")

    made = runner.from_settings(Settings(quarto_path=quarto, render_timeout_seconds=30))

    assert isinstance(made, LocalRunner)
    assert made.quarto == quarto


@pytest.mark.parametrize(
    "settings", [{"render_runner": "docker"}, {"render_timeout_seconds": 0}], ids=str
)
def test_unknown_runners_and_bad_limits_are_refused_at_start(settings: dict):
    # ADR-0007 (changed 2026-12-09): only the local runner exists for now.
    with pytest.raises(ValidationError):
        Settings(**settings)
