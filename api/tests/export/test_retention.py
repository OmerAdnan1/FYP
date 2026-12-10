"""Retention for render outputs: old draft exports go, everything people may need stays."""

import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.models import User
from app.export import retention
from app.export.models import RenderOutput

NOW = datetime.now(UTC)
OLD = NOW - timedelta(days=10)  # past the 7-day draft retention
RECENT = NOW - timedelta(days=1)


@pytest.fixture(autouse=True)
def clean_slate(db: Session, tmp_path: Path) -> None:
    """The sweep covers every organization, and the test database may already hold other
    exports. Sweep once first (inside the test's transaction, which is rolled back, and
    against an empty temporary folder), so each test counts only its own rows."""
    retention.sweep(db, tmp_path / "renders", now=NOW, keep_draft_days=7)


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    response = client.post("/documents", json={"title": "Bid", "document_type": "x"})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def add(db: Session, draft: dict, alpha_author: User, tmp_path: Path):
    """Add a stored export (row and, unless told not to, its file)."""

    def add_output(
        *,
        sha: str,
        state: str = "draft",
        created: datetime = OLD,
        served: datetime | None = None,
        with_file: bool = True,
    ) -> RenderOutput:
        output = RenderOutput(
            id=uuid.uuid4(),
            org_id=alpha_author.org_id,
            document_id=uuid.UUID(draft["document_id"]),
            version_id=uuid.UUID(draft["id"]),
            commit_sha=sha,
            template_ref="starter@v1",
            format="pdf",
            state=state,
            size_bytes=4,
            renderer_version="q-test",
            duration_ms=1,
            created_at=created,
            last_served_at=served,
        )
        db.add(output)
        db.flush()
        if with_file:
            path = file_of(tmp_path / "renders", output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"%PDF")
        return output

    return add_output


def file_of(render_dir: Path, output: RenderOutput) -> Path:
    return render_dir / str(output.org_id) / f"{output.id}.{output.format}"


def sweep(db: Session, tmp_path: Path) -> retention.SweepReport:
    return retention.sweep(db, tmp_path / "renders", now=NOW, keep_draft_days=7)


def test_an_old_draft_export_of_an_earlier_save_is_removed(
    db: Session, draft: dict, add, tmp_path: Path
):
    old = add(sha="1" * 40)

    report = sweep(db, tmp_path)

    assert db.get(RenderOutput, old.id) is None
    assert not file_of(tmp_path / "renders", old).exists()
    assert (report.rows_deleted, report.files_deleted) == (1, 1)


@pytest.mark.parametrize(
    "kept",
    [
        {"sha": "head"},  # the draft's current head: someone may export it again
        {"sha": "2" * 40, "created": RECENT},  # younger than 7 days
        {"sha": "3" * 40, "served": RECENT},  # still being downloaded
        {"sha": "4" * 40, "state": "submitted"},
        {"sha": "5" * 40, "state": "returned"},
        {"sha": "6" * 40, "state": "approved"},
        {"sha": "7" * 40, "state": "superseded"},
    ],
    ids=["head", "recent", "served recently", "submitted", "returned", "approved", "superseded"],
)
def test_exports_people_may_need_are_kept(
    db: Session, draft: dict, add, tmp_path: Path, kept: dict
):
    if kept["sha"] == "head":
        kept = {**kept, "sha": draft["head_sha"]}
    output = add(**kept)

    report = sweep(db, tmp_path)

    assert db.get(RenderOutput, output.id) is not None
    assert file_of(tmp_path / "renders", output).exists()
    assert report == retention.SweepReport()


def test_a_row_whose_file_is_gone_is_removed(db: Session, add, tmp_path: Path):
    lost = add(sha="8" * 40, state="approved", with_file=False)

    report = sweep(db, tmp_path)

    assert db.get(RenderOutput, lost.id) is None
    assert (report.rows_deleted, report.files_deleted) == (1, 0)


def test_a_file_with_no_row_is_removed_once_it_is_an_hour_old(
    db: Session, alpha_author: User, tmp_path: Path
):
    folder = tmp_path / "renders" / str(alpha_author.org_id)
    folder.mkdir(parents=True)
    stray = folder / f"{uuid.uuid4()}.pdf"
    stray.write_bytes(b"%PDF")
    two_hours_ago = (NOW - timedelta(hours=2)).timestamp()
    os.utime(stray, (two_hours_ago, two_hours_ago))
    # A render in progress writes its file a moment before its row: leave new files alone.
    fresh = folder / f"{uuid.uuid4()}.docx.partial"
    fresh.write_bytes(b"PK")

    report = sweep(db, tmp_path)

    assert not stray.exists()
    assert fresh.exists()
    assert report.orphans_deleted == 1


def test_an_empty_or_missing_render_folder_is_fine(db: Session, tmp_path: Path):
    assert sweep(db, tmp_path) == retention.SweepReport()
