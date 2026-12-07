"""Compare any two versions of one document (spec section 6). Read-only."""

import json
import uuid
from dataclasses import asdict
from pathlib import Path

from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.compare import details
from app.compare.schemas import CompareOut, InputChangeOut, SectionChangeOut, VersionRef
from app.compare.sections import SectionChange, compare
from app.config import get_settings
from app.documents import git_store, layout
from app.errors import InvalidInput
from app.versions import service as versions
from quorum_engine import format_check, tables


def compare_versions(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    before_id: uuid.UUID,
    after_id: uuid.UUID,
) -> CompareOut:
    # content_of only finds versions in the caller's organization (404 otherwise).
    before = versions.content_of(db, repos_dir, user, before_id)
    after = versions.content_of(db, repos_dir, user, after_id)
    if before.document.id != after.document.id:
        raise InvalidInput("Both versions must be of the same document.")

    before_files = git_store.read_files(before.path, before.sha)
    after_files = git_store.read_files(after.path, after.sha)
    pandoc = format_check.find_pandoc(get_settings().pandoc_path)  # 503 if missing
    return CompareOut(
        before=_ref(before),
        after=_ref(after),
        sections=[_with_details(change, pandoc) for change in compare(before_files, after_files)],
        inputs=_inputs_changed(before_files, after_files),
    )


def _with_details(change: SectionChange, pandoc: Path) -> SectionChangeOut:
    fields = asdict(change)
    if change.status != "unchanged":
        before, after = change.before or "", change.after or ""
        fields["gaps_closed"], fields["gaps_opened"] = details.gaps_changed(before, after)
    if change.status == "edited":
        fields["values"] = [asdict(value) for value in details.values_changed(before, after)]
        fields["pictures"] = [asdict(p) for p in details.pictures_changed(before, after)]
        fields["tables"] = [asdict(table) for table in _tables_changed(before, after, pandoc)]
    return SectionChangeOut(**fields)


def _tables_changed(before: str, after: str, pandoc: Path) -> list[tables.TableChange]:
    if "|" not in before and "|" not in after:
        return []  # no pipe or grid table: skip running Pandoc
    return tables.compare_tables(
        tables.tables_in(format_check.to_ast(pandoc, before)),
        tables.tables_in(format_check.to_ast(pandoc, after)),
    )


def _inputs_changed(before_files: dict, after_files: dict) -> list[InputChangeOut]:
    old = json.loads(before_files.get(layout.INPUTS_FILE, b"{}"))
    new = json.loads(after_files.get(layout.INPUTS_FILE, b"{}"))
    changes = []
    for key in sorted(set(old) | set(new)):
        was, now = _shown(old.get(key)), _shown(new.get(key))
        if was != now:
            changes.append(InputChangeOut(key=key, before=was, after=now))
    return changes


def _shown(entry: dict | None) -> str | None:
    """An input as people read it ("1,200 PKR"), or None while nobody has supplied it."""
    if not isinstance(entry, dict) or not entry.get("value"):
        return None
    return f"{entry['value']} {entry.get('unit') or ''}".strip()


def _ref(content: versions.Content) -> VersionRef:
    version = content.version
    return VersionRef(id=version.id, number=version.number, state=version.state, sha=content.sha)
