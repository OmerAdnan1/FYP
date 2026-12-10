"""Export through the API: queue a render Job, run the worker, download, and hit the cache."""

import io
import uuid
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import Organization, Role, User
from app.auth.seed import ALPHA_ID
from app.documents import git_store, layout
from app.documents.models import Document
from app.export import runner
from app.export import service as export
from app.export.models import RenderOutput
from app.jobs import service as jobs
from app.versions import service as versions

try:
    runner.find_quarto()
    HAS_QUARTO = True
except runner.RenderFailed:
    HAS_QUARTO = False

pytestmark = [
    pytest.mark.skipif(not HAS_QUARTO, reason="Quarto not installed"),
    pytest.mark.usefixtures("pandoc"),  # submit runs the format check
]

HANDLERS = {export.JOB_KIND: export.run_render_job}


@pytest.fixture(autouse=True)
def folders(monkeypatch, repos_dir: Path, tmp_path: Path) -> Path:
    """The worker uses the test's repos and a temporary render folder."""
    renders = tmp_path / "renders"
    monkeypatch.setattr(export, "repos_dir", lambda: repos_dir)
    monkeypatch.setattr(export, "render_dir", lambda: renders)
    return renders


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    response = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": "tender_response"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def render(client: TestClient, db: Session, version_id: str, to: str = "docx") -> dict:
    """Ask for an export, let the worker run, and return the finished Job."""
    response = client.post(f"/versions/{version_id}/render", params={"format": to})
    assert response.status_code == 202, response.text
    jobs.run_one(db, HANDLERS)
    return client.get(f"/jobs/{response.json()['id']}").json()


def download(client: TestClient, job: dict):
    return client.get(f"/render-outputs/{job['result']['render_output_id']}/file")


def word_text(data: bytes) -> str:
    return zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()


def test_a_draft_exports_to_pdf(client: TestClient, db: Session, draft: dict):
    job = render(client, db, draft["id"], "pdf")

    assert job["state"] == "succeeded", job
    assert job["result"]["cached"] is False
    file = download(client, job)
    assert file.status_code == 200
    assert file.content.startswith(b"%PDF")
    assert file.headers["content-type"] == "application/pdf"
    assert "Response-to-Beta-RFP-v1-draft.pdf" in file.headers["content-disposition"]


def test_a_draft_export_is_stamped_with_its_head(client: TestClient, db: Session, draft: dict):
    text = word_text(download(client, render(client, db, draft["id"])).content)

    assert "DRAFT, NOT APPROVED" in text
    assert f"Commit {draft['head_sha']}" in text
    assert f"Version draft v1 · ID {draft['id']}" in text


def test_the_second_request_uses_the_cache(
    client: TestClient, db: Session, draft: dict, folders: Path
):
    first = render(client, db, draft["id"])

    response = client.post(f"/versions/{draft['id']}/render", params={"format": "docx"})

    second = response.json()
    assert second["state"] == "succeeded"  # finished at once, no worker needed
    assert second["result"] == {
        "render_output_id": first["result"]["render_output_id"],
        "cached": True,
    }
    assert len(list(folders.rglob("*.docx"))) == 1


def test_a_lost_file_is_rendered_again_instead_of_404_forever(
    client: TestClient, db: Session, draft: dict
):
    first = render(client, db, draft["id"])
    lost = db.get(RenderOutput, uuid.UUID(first["result"]["render_output_id"]))
    export.file_path(lost).unlink()

    response = client.post(f"/versions/{draft['id']}/render", params={"format": "docx"})

    assert response.json()["state"] == "queued"  # not a cache hit on a missing file
    assert db.get(RenderOutput, lost.id) is None  # the stale row is gone
    jobs.run_one(db, HANDLERS)
    second = client.get(f"/jobs/{response.json()['id']}").json()
    assert second["state"] == "succeeded"
    assert download(client, second).status_code == 200


def test_two_renders_of_the_same_file_keep_one_row_and_one_file(
    client: TestClient, db: Session, draft: dict, folders: Path, monkeypatch
):
    first = render(client, db, draft["id"])
    # The second Job misses the cache, as if it looked before the first one stored its row.
    monkeypatch.setattr(export, "_cached", lambda *args: None)
    response = client.post(f"/versions/{draft['id']}/render", params={"format": "docx"})

    jobs.run_one(db, HANDLERS)
    second = client.get(f"/jobs/{response.json()['id']}").json()

    assert second["state"] == "succeeded", second
    assert second["result"]["render_output_id"] == first["result"]["render_output_id"]
    rows = db.scalars(
        select(RenderOutput).where(RenderOutput.version_id == uuid.UUID(draft["id"]))
    ).all()
    assert len(rows) == 1
    assert len(list(folders.rglob("*.docx"))) == 1  # the duplicate file was deleted


def test_a_change_to_the_renderer_renders_again(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    """Cached files keep the look they were rendered with, so a change to Quorum's render
    code (or the extension, or Quarto) must not serve them again (ADR-0009)."""
    first = render(client, db, draft["id"])
    monkeypatch.setattr(export.quarto, "RENDER_CODE_VERSION", export.quarto.RENDER_CODE_VERSION + 1)

    second = render(client, db, draft["id"])

    assert second["result"]["cached"] is False
    assert second["result"]["render_output_id"] != first["result"]["render_output_id"]


def test_an_output_records_its_renderer_and_render_time(
    client: TestClient, db: Session, draft: dict
):
    job = render(client, db, draft["id"])

    output = db.get(RenderOutput, uuid.UUID(job["result"]["render_output_id"]))
    assert output.renderer_version.startswith("q")
    assert output.duration_ms > 0
    assert output.last_served_at is None


def test_a_download_records_when_it_was_served(client: TestClient, db: Session, draft: dict):
    job = render(client, db, draft["id"])

    assert download(client, job).status_code == 200

    output = db.get(RenderOutput, uuid.UUID(job["result"]["render_output_id"]))
    db.refresh(output)
    assert output.last_served_at is not None


def test_a_new_save_is_rendered_again(client: TestClient, db: Session, draft: dict):
    first = render(client, db, draft["id"])
    key = draft["sections"][0]["key"]
    client.put(
        f"/versions/{draft['id']}/sections/{key}",
        json={"content": "## Introduction\n\nChanged.\n", "expected_head": draft["head_sha"]},
    )

    second = render(client, db, draft["id"])

    assert second["result"]["render_output_id"] != first["result"]["render_output_id"]


def test_an_approved_version_has_no_draft_stamp(
    client: TestClient, db: Session, draft: dict, alpha_reviewer: User, login
):
    submitted = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
    ).json()
    login(alpha_reviewer)
    client.post(f"/versions/{draft['id']}/decision", json={"decision": "approve"})

    text = word_text(download(client, render(client, db, draft["id"])).content)

    assert "DRAFT" not in text
    assert f"Version v1 · Approved · Commit {submitted['commit_sha']}" in text


def test_a_failed_render_is_retried(client: TestClient, db: Session, draft: dict, monkeypatch):
    def broken(*args, **kwargs):
        raise runner.RenderFailed("render_failed", "Quarto failed with exit code 1")

    monkeypatch.setattr(export.quarto, "render", broken)

    job = render(client, db, draft["id"])

    assert (job["state"], job["error_code"], job["attempts"]) == ("queued", "render_failed", 1)


@pytest.mark.parametrize("code", ["render_output_invalid", "render_too_large"])
def test_a_bad_output_fails_at_once_and_stores_nothing(
    client: TestClient, db: Session, draft: dict, folders: Path, monkeypatch, code: str
):
    def bad_output(*args, **kwargs):
        raise runner.RenderFailed(code)

    monkeypatch.setattr(export.quarto, "render", bad_output)

    job = render(client, db, draft["id"])

    # The same input gives the same output, so retrying would not help.
    assert (job["state"], job["error_code"], job["attempts"]) == ("failed", code, 1)
    assert not folders.exists() or not any(folders.rglob("*.*"))


def test_no_database_transaction_is_open_while_quarto_runs(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    """A render can take minutes; holding a pooled connection in a transaction that long
    would starve the API (R3-14)."""
    seen = {}

    class Watching:
        name = "fake"

        def version(self):
            return "0.0-fake"

        def run(self, folder, args, limits):
            seen["in_transaction"] = db.in_transaction()
            return runner.RunResult(exit_code=1, timed_out=False, duration_ms=5)

    monkeypatch.setattr(export.runner, "from_settings", lambda settings: Watching())

    job = render(client, db, draft["id"])

    assert seen == {"in_transaction": False}
    # The failure is still recorded on the Job afterwards.
    assert (job["state"], job["error_code"]) == ("queued", "render_failed")


def test_a_render_that_takes_too_long_is_stopped_and_retried(
    client: TestClient, db: Session, draft: dict, monkeypatch
):
    seen = {}

    class TooSlow:
        name = "fake"

        def version(self):
            return "0.0-fake"

        def run(self, folder, args, limits):
            seen["timeout"] = limits.timeout_seconds
            return runner.RunResult(exit_code=-9, timed_out=True, duration_ms=1000)

    monkeypatch.setattr(export.runner, "from_settings", lambda settings: TooSlow())
    monkeypatch.setattr(export.config.get_settings(), "render_timeout_seconds", 1)

    job = render(client, db, draft["id"])

    assert seen["timeout"] == 1  # the setting reaches the runner
    assert (job["state"], job["error_code"], job["attempts"]) == ("queued", "render_timeout", 1)


def tamper(repos_dir: Path, org: Organization, draft: dict, change) -> None:
    """Commit straight into the document's repo, past the save route's format check, the way
    a bug or someone with disk access could. `change` edits the files in place."""
    path = versions.repo_path(repos_dir, org.id, uuid.UUID(draft["document_id"]))
    files = git_store.read_files(path, draft["head_sha"])
    before = dict(files)
    change(files, draft["sections"][0]["key"])
    git_store.commit_changes(
        path,
        expected_head=draft["head_sha"],
        changes={name: data for name, data in files.items() if before.get(name) != data},
        author=git_store.Author(user_id="test", name="Test"),
        message="tampered",
    )


def add_to_section(text: str):
    def change(files: dict[str, bytes], key: str) -> None:
        files[layout.section_path(key)] += b"\n" + text.encode() + b"\n"

    return change


def change_document(old: bytes, new: bytes):
    def change(files: dict[str, bytes], key: str) -> None:
        assert old in files[layout.DOCUMENT_FILE]
        files[layout.DOCUMENT_FILE] = files[layout.DOCUMENT_FILE].replace(old, new)

    return change


UNSAFE_CHANGES = {
    "code cell": add_to_section("```{python}\nopen('ran.txt', 'w')\n```"),
    "raw typst": add_to_section('```{=typst}\n#import "@preview/cetz:0.3.0": *\n```'),
    "include of an outside file": add_to_section("{{< include ../../outside.qmd >}}"),
    "picture from the web": add_to_section("![logo](https://example.com/logo.png)"),
    "picture outside the document": add_to_section("![logo](../assets/logo.png)"),
    "filter in the front matter": change_document(
        b"toc: true", b"filters:\n  - evil.lua\ntoc: true"
    ),
    "extra line in document.qmd": change_document(
        b"{{< include sections/", b"{{< include ../outside.qmd >}}\n\n{{< include sections/"
    ),
}


@pytest.mark.parametrize("change", UNSAFE_CHANGES.values(), ids=UNSAFE_CHANGES.keys())
def test_an_unsafe_version_is_refused_and_gives_no_file(
    client: TestClient,
    db: Session,
    draft: dict,
    repos_dir: Path,
    alpha: Organization,
    folders: Path,
    change,
):
    tamper(repos_dir, alpha, draft, change)

    job = render(client, db, draft["id"])

    assert (job["state"], job["error_code"]) == ("failed", "format_check_failed")
    assert not folders.exists() or not any(folders.rglob("*.docx"))


def test_unknown_format_is_422(client: TestClient, draft: dict):
    response = client.post(f"/versions/{draft['id']}/render", params={"format": "html"})

    assert response.status_code == 422


def test_another_org_cannot_export_or_download(
    client: TestClient, db: Session, draft: dict, beta_author: User, login
):
    job = render(client, db, draft["id"])
    login(beta_author)

    assert (
        client.post(f"/versions/{draft['id']}/render", params={"format": "pdf"}).status_code == 404
    )
    assert download(client, job).status_code == 404
    assert client.get(f"/jobs/{job['id']}").status_code == 404


def test_a_new_document_gets_its_organizations_template(
    client: TestClient, db: Session, login, draft: dict
):
    seeded_alpha = db.get(Organization, ALPHA_ID)
    if seeded_alpha is None:  # the test rolls back, so this never stays
        seeded_alpha = Organization(id=ALPHA_ID, name="Alpha")
        db.add(seeded_alpha)
    author = User(org_id=ALPHA_ID, email="t-author@alpha.test", name="T", role=Role.AUTHOR)
    db.add(author)
    db.flush()
    login(author)

    created = client.post(
        "/documents", json={"title": "Bid", "document_type": "tender_response"}
    ).json()

    assert created["template_ref"] == "alpha-tender@v1"
    assert draft["template_ref"] == "starter@v1"  # an organization without its own


@pytest.mark.parametrize(
    ("template_ref", "code"),
    [("alpha-tender@v1", "template_not_allowed"), ("gone@v1", "template_missing")],
)
def test_a_template_that_is_missing_or_not_the_orgs_fails_the_job(
    client: TestClient, db: Session, draft: dict, template_ref: str, code: str
):
    # The test organization isn't the seeded Alpha that owns alpha-tender.
    db.get(Document, uuid.UUID(draft["document_id"])).template_ref = template_ref
    db.flush()

    job = render(client, db, draft["id"])

    assert (job["state"], job["error_code"]) == ("failed", code)
