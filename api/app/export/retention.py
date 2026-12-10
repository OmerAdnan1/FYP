"""Retention for render outputs (ADR-0009, contract section 3), run by the nightly reconcile.

Every export of a draft save adds a file, so without this `RENDER_DIR` only grows. What
goes:

1. Draft exports of an earlier save (not the draft's current head) that nobody created or
   downloaded in the last `keep_draft_days` days. A new export renders again if needed.
2. Rows whose file is gone (a cache hit would fail anyway).
3. Files with no row, once they are an hour old (a render writes its file a moment before
   its row, so newer files may belong to a render in progress).

Exports of submitted, returned, approved and superseded versions are always kept. It logs
counts only (rule 8), and every query carries the org_id of the folder it is looking at.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.export.models import RenderOutput
from app.versions.models import DocumentVersion

logger = logging.getLogger(__name__)

ORPHAN_GRACE = timedelta(hours=1)


@dataclass
class SweepReport:
    rows_deleted: int = 0
    files_deleted: int = 0  # files of deleted rows
    orphans_deleted: int = 0  # files that had no row


def sweep(db: Session, render_dir: Path, *, now: datetime, keep_draft_days: int) -> SweepReport:
    report = SweepReport()
    # Organizations with a render folder, and those with rows (their folder may be gone).
    org_ids = set(db.scalars(select(RenderOutput.org_id).distinct()))
    if render_dir.is_dir():
        org_ids |= {_uuid(folder.name) for folder in render_dir.iterdir() if folder.is_dir()}
    org_ids.discard(None)  # folders that aren't an organization id
    for org_id in sorted(org_ids, key=str):
        _sweep_org(db, render_dir / str(org_id), org_id, now, keep_draft_days, report)
    logger.info(
        "render retention: %d rows deleted, %d files deleted, %d orphan files deleted",
        report.rows_deleted,
        report.files_deleted,
        report.orphans_deleted,
    )
    return report


def _sweep_org(
    db: Session,
    folder: Path,
    org_id: uuid.UUID,
    now: datetime,
    keep_draft_days: int,
    report: SweepReport,
) -> None:
    rows = db.execute(
        select(RenderOutput, DocumentVersion.head_sha)
        .join(DocumentVersion, DocumentVersion.id == RenderOutput.version_id)
        .where(RenderOutput.org_id == org_id)
    ).all()
    cutoff = now - timedelta(days=keep_draft_days)
    kept_names = set()
    files_to_delete = []
    for output, head_sha in rows:
        name = f"{output.id}.{output.format}"
        if not (folder / name).is_file():
            db.delete(output)
            report.rows_deleted += 1
        elif _old_draft(output, head_sha, cutoff):
            db.delete(output)
            files_to_delete.append(folder / name)
            report.rows_deleted += 1
        else:
            kept_names.add(name)
    # Rows first: if a file then fails to delete, it has no row and goes as an orphan later.
    db.commit()
    for path in files_to_delete:
        path.unlink(missing_ok=True)
        report.files_deleted += 1

    for path in folder.iterdir() if folder.is_dir() else []:
        if not path.is_file() or path.name in kept_names:
            continue
        modified = datetime.fromtimestamp(path.stat().st_mtime, now.tzinfo)
        if modified < now - ORPHAN_GRACE:
            path.unlink(missing_ok=True)
            report.orphans_deleted += 1


def _old_draft(output: RenderOutput, head_sha: str | None, cutoff: datetime) -> bool:
    """A draft export of an earlier save, not created or downloaded since `cutoff`."""
    last_used = max(output.created_at, output.last_served_at or output.created_at)
    return output.state == "draft" and output.commit_sha != head_sha and last_used < cutoff


def _uuid(text: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(text)
    except ValueError:
        return None
