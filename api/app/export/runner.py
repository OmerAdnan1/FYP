"""How Quarto is run, kept apart from what is rendered (ADR-0007).

A `Runner` starts Quarto in a folder and waits for it. There is one runner for now,
`LocalRunner`: Quarto runs as a process of its own with only the environment it needs (no
server secrets, proxies pointed at a closed port), and on timeout the whole process tree
is killed, not just Quarto, so Pandoc and Typst never keep running on the worker.
The team decided against Docker for the demo (2026-12-09); a `DockerRunner` can be added
later behind the same interface.
"""

import functools
import os
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.config import Settings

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


class RenderFailed(Exception):
    """A render did not give a file. `code` is stored on the Job (see the contract's error
    table); the message holds no document text."""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class Limits:
    timeout_seconds: int = 180  # the whole render, per attempt
    max_output_mb: int = 50  # a bigger file is refused (render_too_large)


@dataclass(frozen=True)
class RunResult:
    exit_code: int
    timed_out: bool
    duration_ms: int


class Runner(Protocol):
    name: str

    def version(self) -> str: ...  # Quarto's version, like "1.11.9"

    def run(self, folder: Path, args: list[str], limits: Limits) -> RunResult: ...


class LocalRunner:
    """Quarto as a subprocess of the worker. Enforces the time limit only."""

    name = "local"

    def __init__(self, quarto: Path):
        self.quarto = quarto

    def version(self) -> str:
        """`quarto --version`, asked once per Quarto per process (it takes a moment)."""
        return _version_of(self.quarto)

    def run(self, folder: Path, args: list[str], limits: Limits) -> RunResult:
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                [str(self.quarto), *args],
                cwd=folder,
                env=offline_environment(),
                # Quarto's output can quote the document (rule 8), so it is not kept.
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **_own_process_group(),
            )
        except OSError as error:
            message = f"Quarto could not start: {type(error).__name__}"
            raise RenderFailed("render_failed", message) from error
        timed_out = False
        try:
            process.wait(timeout=limits.timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(process)
            process.wait()
        duration_ms = int((time.monotonic() - started) * 1000)
        return RunResult(exit_code=process.returncode, timed_out=timed_out, duration_ms=duration_ms)


@functools.cache
def _version_of(quarto: Path) -> str:
    try:
        printed = subprocess.run(
            [str(quarto), "--version"],
            env=offline_environment(),
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise RenderFailed("quarto_missing", "Quarto did not say its version") from error
    return printed.strip()


def from_settings(settings: Settings) -> Runner:
    """The runner the settings ask for. Raises RenderFailed("quarto_missing")."""
    # Settings only accept "local" (ADR-0007, changed 2026-12-09).
    return LocalRunner(find_quarto(settings.quarto_path))


def find_quarto(configured: Path | None = None) -> Path:
    """The configured Quarto, else the one on PATH, else the Windows install location."""
    candidates = [Path(configured)] if configured else []
    if on_path := shutil.which("quarto"):
        candidates.append(Path(on_path))
    candidates.append(_WINDOWS_QUARTO)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RenderFailed(
        "quarto_missing", "Quarto not found: install Quarto 1.11.9 or set QUARTO_PATH."
    )


def offline_environment() -> dict[str, str]:
    """Only what Quarto needs to start, so the server's secrets (database URL, API keys)
    never reach it, with every proxy set to a closed local port, so a fetch that slips past
    the format check fails at once. This is not a sandbox (ADR-0007)."""
    environment = {name: os.environ[name] for name in _KEEP_VARIABLES if name in os.environ}
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        environment[name] = NO_NETWORK_PROXY
        environment[name.lower()] = NO_NETWORK_PROXY
    return environment


def _own_process_group() -> dict:
    """Start the process as the head of its own group, so its children can be found."""
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _kill_tree(process: subprocess.Popen) -> None:
    """Kill the process and everything it started (Quarto runs Deno, Pandoc and Typst)."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        try:
            # start_new_session made the process the leader of a group with its own id.
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass  # it finished just now
    process.kill()  # in case taskkill or killpg missed the process itself
