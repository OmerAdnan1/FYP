"""Nightly reconcile and backup of the document repos (plan D4-3).

Git and PostgreSQL are written in two steps, so a crash between them can leave them out
of step. This puts the safe cases right and reports the rest; it never changes approved
or submitted content, and never deletes a repo.

1. A repo folder with no document row (a create that failed after the repo was made) is
   moved to `{repos_dir}/_orphans/<time>/`, for a person to look at.
2. A tag `v{N}` whose version is still a draft in the database (a submit that failed after
   tagging) is undone: the draft branch comes back at the tag. Done under the same row lock
   that submit takes, so it never races a submit.
3. Every submitted version's tag is checked against the SHA in the database. A mismatch
   is reported, never "fixed": a person decides.
4. Every document repo is backed up with `git bundle --all` into
   `{backup_dir}/<date>/<org_id>/<document_id>.bundle` and verified. Days older than
   `backup_keep_days` are removed.
5. Old draft exports are removed (`app.export.retention`, rules in its docstring).

Run it once a night from the server's scheduler (from `api/`):

    uv run python -m app.maintenance.reconcile

It logs ids, states and counts only (rule 8). It works per organization: every query
carries the org_id of the folder it is looking at.
"""

import logging
import shutil
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.documents import git_store
from app.documents.models import Document
from app.export import retention
from app.versions.models import DocumentVersion
from app.versions.workflow import VersionState

logger = logging.getLogger(__name__)

ORPHANS = "_orphans"
GRACE = timedelta(hours=1)  # a repo younger than this may belong to a create in progress
GIT_TIMEOUT_SECONDS = 120


@dataclass
class Report:
    orphan_repos_moved: list[str] = field(default_factory=list)  # "<org_id>/<document_id>"
    submits_undone: list[str] = field(default_factory=list)  # version ids
    tag_mismatches: list[str] = field(default_factory=list)  # version ids
    missing_drafts: list[str] = field(default_factory=list)  # draft version ids
    backups: int = 0
    backup_failures: list[str] = field(default_factory=list)  # document ids


def run(
    db: Session,
    repos_dir: Path,
    backup_dir: Path,
    *,
    keep_days: int,
    now: datetime | None = None,
) -> Report:
    now = now or datetime.now(UTC)
    report = Report()
    day_folder = backup_dir / now.strftime("%Y-%m-%d")
    for org_folder in sorted(repos_dir.iterdir()) if repos_dir.is_dir() else []:
        org_id = _uuid(org_folder.name)
        if org_id is None:
            continue  # _orphans and anything else that isn't an organization
        documents = {
            document.id: document
            for document in db.scalars(select(Document).where(Document.org_id == org_id))
        }
        for repo in sorted(org_folder.glob("*.git")):
            document_id = _uuid(repo.name.removesuffix(".git"))
            if document_id is None or document_id not in documents:
                _move_orphan(repo, repos_dir, org_id, now, report)
                continue
            _check_versions(db, repo, org_id, document_id, report)
            _back_up(repo, day_folder / str(org_id) / f"{document_id}.bundle", report)
    _remove_old_backups(backup_dir, now, keep_days)
    logger.info(
        "reconcile: %d orphan repos moved, %d submits undone, %d tag mismatches, "
        "%d missing drafts, %d backups, %d backup failures",
        len(report.orphan_repos_moved),
        len(report.submits_undone),
        len(report.tag_mismatches),
        len(report.missing_drafts),
        report.backups,
        len(report.backup_failures),
    )
    return report


def _move_orphan(
    repo: Path, repos_dir: Path, org_id: uuid.UUID, now: datetime, report: Report
) -> None:
    modified = datetime.fromtimestamp(repo.stat().st_mtime, UTC)
    if now - modified < GRACE:
        return
    target = repos_dir / ORPHANS / now.strftime("%Y%m%dT%H%M%SZ") / str(org_id) / repo.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(repo), str(target))
    report.orphan_repos_moved.append(f"{org_id}/{repo.name.removesuffix('.git')}")
    logger.warning("reconcile: moved orphan repo %s/%s", org_id, repo.name)


def _check_versions(
    db: Session, repo: Path, org_id: uuid.UUID, document_id: uuid.UUID, report: Report
) -> None:
    tags = git_store.version_tags(repo)
    versions = db.scalars(
        select(DocumentVersion)
        .where(DocumentVersion.org_id == org_id, DocumentVersion.document_id == document_id)
        .order_by(DocumentVersion.number)
    ).all()
    for version in versions:
        if version.state == VersionState.DRAFT:
            if version.number in tags:
                _undo_failed_submit(db, repo, org_id, version.id, report)
            elif git_store.draft_head(repo) is None:
                report.missing_drafts.append(str(version.id))
                logger.error("reconcile: draft %s has no draft branch", version.id)
        elif version.commit_sha and tags.get(version.number) != version.commit_sha:
            report.tag_mismatches.append(str(version.id))
            logger.error("reconcile: tag of version %s does not match", version.id)


def _undo_failed_submit(
    db: Session, repo: Path, org_id: uuid.UUID, version_id: uuid.UUID, report: Report
) -> None:
    # The same row lock submit takes: a submit in progress finishes first.
    version = db.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.id == version_id, DocumentVersion.org_id == org_id)
        .with_for_update()
    )
    if (
        version is not None
        and version.state == VersionState.DRAFT
        and version.number in git_store.version_tags(repo)
        and git_store.draft_head(repo) is None
    ):
        version.head_sha = git_store.undo_submit(repo, version_number=version.number)
        report.submits_undone.append(str(version.id))
        logger.warning("reconcile: undid failed submit of version %s", version.id)
    db.commit()  # releases the lock


def _back_up(repo: Path, bundle: Path, report: Report) -> None:
    bundle.parent.mkdir(parents=True, exist_ok=True)
    try:
        for command in (
            ["bundle", "create", str(bundle), "--all"],
            ["bundle", "verify", str(bundle)],
        ):
            subprocess.run(
                [_git(), "-C", str(repo), *command],
                capture_output=True,
                check=True,
                timeout=GIT_TIMEOUT_SECONDS,
            )
        report.backups += 1
    except (OSError, subprocess.SubprocessError) as error:
        report.backup_failures.append(repo.name.removesuffix(".git"))
        logger.error("reconcile: backup of %s failed: %s", repo.name, type(error).__name__)


def _remove_old_backups(backup_dir: Path, now: datetime, keep_days: int) -> None:
    oldest_kept = (now - timedelta(days=keep_days - 1)).strftime("%Y-%m-%d")
    for folder in backup_dir.iterdir() if backup_dir.is_dir() else []:
        # Only folders this job made (YYYY-MM-DD); string order is date order.
        if _is_day(folder.name) and folder.name < oldest_kept:
            shutil.rmtree(folder)


def _is_day(name: str) -> bool:
    try:
        datetime.strptime(name, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _git() -> str:
    git = shutil.which("git")
    if git is None:
        raise OSError("git not found")
    return git


def _uuid(text: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(text)
    except ValueError:
        return None


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    with SessionLocal() as db:
        run(
            db,
            settings.document_repos_dir,
            settings.backup_dir,
            keep_days=settings.backup_keep_days,
        )
        retention.sweep(
            db,
            settings.render_dir,
            now=datetime.now(UTC),
            keep_draft_days=settings.render_keep_draft_days,
        )


if __name__ == "__main__":
    main()
