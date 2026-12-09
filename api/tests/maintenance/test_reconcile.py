"""Nightly reconcile and backup: orphans, failed submits, tag checks, bundles."""

import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pygit2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.models import User
from app.documents import git_store
from app.maintenance import reconcile

pytestmark = pytest.mark.usefixtures("pandoc")  # submits run the format check

LATER = datetime.now(UTC) + timedelta(hours=2)  # past the grace period for new repos


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    response = client.post("/documents", json={"title": "Bid", "document_type": "x"})
    assert response.status_code == 201, response.text
    return response.json()


def repo_of(repos_dir: Path, user: User, version: dict) -> Path:
    return repos_dir / str(user.org_id) / f"{version['document_id']}.git"


def run(db: Session, repos_dir: Path, backups: Path, now: datetime = LATER):
    return reconcile.run(db, repos_dir, backups, keep_days=7, now=now)


def test_every_repo_is_backed_up_and_the_bundle_restores(
    db: Session, repos_dir: Path, tmp_path: Path, draft: dict, alpha_author: User
):
    report = run(db, repos_dir, tmp_path / "backups")

    assert report.backups == 1 and report.backup_failures == []
    bundle = (
        tmp_path
        / "backups"
        / LATER.strftime("%Y-%m-%d")
        / str(alpha_author.org_id)
        / f"{draft['document_id']}.bundle"
    )
    restored = tmp_path / "restored.git"
    subprocess.run(["git", "clone", "--bare", str(bundle), str(restored)], check=True)
    assert git_store.read_files(restored, "draft") == git_store.read_files(
        repo_of(repos_dir, alpha_author, draft), "draft"
    )


def test_an_orphan_repo_is_moved_aside_not_deleted(
    db: Session, repos_dir: Path, tmp_path: Path, draft: dict, alpha_author: User
):
    orphan = repos_dir / str(alpha_author.org_id) / f"{uuid.uuid4()}.git"
    git_store.create_repo(
        orphan, {"a.txt": b"x"}, author=git_store.Author("T", "t"), message="create"
    )

    assert run(db, repos_dir, tmp_path / "b", now=datetime.now(UTC)).orphan_repos_moved == []
    report = run(db, repos_dir, tmp_path / "b")

    assert len(report.orphan_repos_moved) == 1
    assert not orphan.exists()
    assert list((repos_dir / reconcile.ORPHANS).rglob(orphan.name))
    assert repo_of(repos_dir, alpha_author, draft).exists()  # the real one stays


def test_a_failed_submit_is_undone_and_can_be_submitted_again(
    client: TestClient,
    db: Session,
    repos_dir: Path,
    tmp_path: Path,
    draft: dict,
    alpha_author: User,
):
    repo = repo_of(repos_dir, alpha_author, draft)
    # Git was tagged, then the database commit never happened.
    git_store.submit(repo, version_number=1, expected_head=draft["head_sha"])

    report = run(db, repos_dir, tmp_path / "b")

    assert report.submits_undone == [draft["id"]]
    assert git_store.draft_head(repo) == draft["head_sha"]
    assert git_store.version_tags(repo) == {}
    response = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
    )
    assert response.status_code == 200, response.text


def test_a_moved_tag_is_reported_and_left_alone(
    client: TestClient,
    db: Session,
    repos_dir: Path,
    tmp_path: Path,
    draft: dict,
    alpha_author: User,
):
    submitted = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
    ).json()
    repo = repo_of(repos_dir, alpha_author, draft)
    git = pygit2.Repository(str(repo))
    other = git.create_commit(
        None,
        git_store._signature(git_store.Author("T", "t")),
        git_store._signature(git_store.Author("T", "t")),
        "tampered",
        git.TreeBuilder().write(),
        [],
    )
    git.references.create("refs/tags/v1", other, force=True)

    report = run(db, repos_dir, tmp_path / "b")

    assert report.tag_mismatches == [submitted["id"]]
    assert git_store.tag_target(repo, 1) == str(other)  # not "fixed" by the job


def test_old_backup_days_are_removed(db: Session, repos_dir: Path, tmp_path: Path):
    backups = tmp_path / "backups"
    now = datetime(2026, 12, 7, 2, 0, tzinfo=UTC)
    for name in ("2026-11-30", "2026-12-01", "2026-12-06", "notes"):
        (backups / name).mkdir(parents=True)

    run(db, repos_dir, backups, now=now)

    assert sorted(p.name for p in backups.iterdir()) == ["2026-12-01", "2026-12-06", "notes"]
