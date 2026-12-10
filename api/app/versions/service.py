"""Version control: read, save, reorder, submit, decide and start new drafts.

Rules this file keeps:
- Every query filters on the caller's org_id (rule 1).
- Only a Draft changes; a submitted version is a Git tag that never moves (rule 2).
- Git is changed first, and ORM rows only after Git succeeded, so a failed Git
  step leaves the database untouched. The version row is locked (`FOR UPDATE`)
  while saving, so two saves to one draft never race.
- Every save passes the format check before it is committed (rule 6): a save checks
  the saved section, an order change the new sections, and submit the whole document.
- Logs carry ids and states only (rule 8).
"""

import json
import logging
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import Role
from app.auth.session import SessionUser
from app.config import get_settings
from app.documents import git_store, images, layout
from app.documents.models import Document
from app.errors import (
    Conflict,
    Forbidden,
    FormatProblems,
    IntegrityFailure,
    InvalidInput,
    NotFound,
)
from app.versions.models import DocumentVersion, EditEvent, VersionEvent
from app.versions.schemas import (
    AssetOut,
    CommitOut,
    InputIn,
    OrderItem,
    SectionOut,
    VersionOut,
)
from app.versions.workflow import VersionState, can_start_new_draft, move
from quorum_engine import format_check

logger = logging.getLogger(__name__)


def repo_path(repos_dir: Path, org_id: uuid.UUID, document_id: uuid.UUID) -> Path:
    # Built only from database ids, never from request text.
    return repos_dir / str(org_id) / f"{document_id}.git"


def git_author(user: SessionUser) -> git_store.Author:
    return git_store.Author(user_id=str(user.id), name=user.name)


# --- read -------------------------------------------------------------------


def get_version(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID
) -> VersionOut:
    version, document = _load(db, user, version_id)
    path = repo_path(repos_dir, document.org_id, document.id)
    ref = _content_ref(path, version)
    files = git_store.read_files(path, ref)
    head = ref if version.state == VersionState.DRAFT else None
    return _to_out(version, document, files, head)


@dataclass(frozen=True)
class Content:
    """Exactly what a version holds right now: its rows, repo and commit."""

    version: DocumentVersion
    document: Document
    path: Path
    sha: str


def content_of(db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID) -> Content:
    """The version (in the caller's organization) and the commit its content is at."""
    version, document = _load(db, user, version_id)
    path = repo_path(repos_dir, document.org_id, document.id)
    return Content(version, document, path, _content_ref(path, version))


def read_asset(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID, name: str
) -> tuple[bytes, str]:
    """A picture's bytes and media type, as stored in this version."""
    media_type = images.media_type(name)
    if media_type is None:
        raise NotFound("Picture not found.")
    version, document = _load(db, user, version_id)
    path = repo_path(repos_dir, document.org_id, document.id)
    data = git_store.read_files(path, _content_ref(path, version)).get(f"assets/{name}")
    if data is None:
        raise NotFound("Picture not found.")
    return data, media_type


def history(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID
) -> list[CommitOut]:
    version, document = _load(db, user, version_id)
    path = repo_path(repos_dir, document.org_id, document.id)
    commits = git_store.history(path, _content_ref(path, version))
    return [CommitOut(**commit.__dict__) for commit in commits]


# --- edit a draft -----------------------------------------------------------


def save_section(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    version_id: uuid.UUID,
    *,
    key: str,
    content: str,
    expected_head: str,
) -> VersionOut:
    version, document = _load(db, user, version_id, lock=True)
    _require_editable(version, user)
    path = repo_path(repos_dir, document.org_id, document.id)
    files = git_store.read_files(path, git_store.DRAFT)
    if key not in layout.section_order(files[layout.DOCUMENT_FILE]):
        raise NotFound("Section not found.")

    source = content.encode()
    _check_format({**files, layout.section_path(key): source}, only={key})
    new_head = git_store.commit_changes(
        path,
        expected_head=expected_head,
        changes={layout.section_path(key): source},
        author=git_author(user),
        message=f"edit: {layout.section_title(source)}",
    )
    _record_commit(db, version, user, new_head, kind="edit", section_key=key)
    db.commit()
    return get_version(db, repos_dir, user, version_id)


def set_input(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    version_id: uuid.UUID,
    *,
    key: str,
    body: InputIn,
) -> VersionOut:
    """Record a value a person supplied for an input, with who and when (rules 4 and 9)."""
    version, document = _load(db, user, version_id, lock=True)
    _require_editable(version, user)
    path = repo_path(repos_dir, document.org_id, document.id)
    files = git_store.read_files(path, git_store.DRAFT)
    sources = [
        files.get(layout.section_path(section), b"")
        for section in layout.section_order(files[layout.DOCUMENT_FILE])
    ]
    if key not in layout.input_keys(sources):
        raise InvalidInput("No section uses this input.")

    inputs = json.loads(files.get(layout.INPUTS_FILE, b"{}"))
    inputs[key] = {
        "value": body.value,
        "unit": body.unit or None,
        "source_note": body.source_note,
        "supplied_by": str(user.id),
        "supplied_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    data = json.dumps(inputs, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    new_head = git_store.commit_changes(
        path,
        expected_head=body.expected_head,
        changes={layout.INPUTS_FILE: data.encode()},
        author=git_author(user),
        message=f"input: {key}",
    )
    _record_commit(db, version, user, new_head, kind="input", section_key=None)
    db.commit()
    return get_version(db, repos_dir, user, version_id)


def set_order(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    version_id: uuid.UUID,
    *,
    items: list[OrderItem],
    expected_head: str,
) -> VersionOut:
    """Add (items with a title), keep and reorder (items with a key), and remove (left out)."""
    version, document = _load(db, user, version_id, lock=True)
    _require_editable(version, user)
    path = repo_path(repos_dir, document.org_id, document.id)
    files = git_store.read_files(path, git_store.DRAFT)
    document_file = files[layout.DOCUMENT_FILE]
    current = layout.section_order(document_file)

    kept = [item.key for item in items if item.key is not None]
    if len(set(kept)) != len(kept):
        raise InvalidInput("A section appears twice in the order.")
    if not set(kept) <= set(current):
        raise InvalidInput("The order names a section this draft does not have.")

    changes: dict[str, bytes | None] = {}
    new_order: list[str] = []
    added: list[str] = []
    added_keys: set[str] = set()
    for item in items:
        if item.key is not None:
            new_order.append(item.key)
            continue
        key, source = layout.new_section(item.title)
        changes[layout.section_path(key)] = source
        new_order.append(key)
        added.append(item.title)
        added_keys.add(key)
    removed = [key for key in current if key not in kept]
    for key in removed:
        changes[layout.section_path(key)] = None
        changes[f"claims/{key}.json"] = None
    changes[layout.DOCUMENT_FILE] = layout.with_order(document_file, new_order)

    # A title becomes a heading, so it could carry a shortcode. Check what was added;
    # references broken by a removal are reported at submit.
    if added_keys:
        after = {**files, **changes}
        _check_format(
            {name: data for name, data in after.items() if data is not None}, only=added_keys
        )
    new_head = git_store.commit_changes(
        path,
        expected_head=expected_head,
        changes=changes,
        author=git_author(user),
        message=_order_message(added, len(removed)),
    )
    _record_commit(db, version, user, new_head, kind="order", section_key=None)
    db.commit()
    return get_version(db, repos_dir, user, version_id)


def upload_asset(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    version_id: uuid.UUID,
    *,
    data: bytes,
    expected_head: str,
) -> AssetOut:
    """Add a picture to assets/ in one commit. The same picture twice is stored once."""
    version, document = _load(db, user, version_id, lock=True)
    _require_editable(version, user)
    image = images.clean(data)
    path = repo_path(repos_dir, document.org_id, document.id)
    if git_store.draft_head(path) != expected_head:
        raise git_store.StaleHead(expected_head)

    asset_path = f"assets/{image.name}"
    if asset_path not in git_store.read_files(path, git_store.DRAFT):
        new_head = git_store.commit_changes(
            path,
            expected_head=expected_head,
            changes={asset_path: image.data},
            author=git_author(user),
            message=f"asset: {image.name}",
        )
        _record_commit(db, version, user, new_head, kind="asset", section_key=None)
        db.commit()
    return AssetOut(
        name=image.name,
        markdown=f"![]({asset_path})",
        version=get_version(db, repos_dir, user, version_id),
    )


def apply_changes(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    version_id: uuid.UUID,
    *,
    files: dict[str, bytes | None],
    order: list[str] | None,
    expected_head: str,
    message: str,
    kind: Literal["ai", "suggestion"] = "ai",
) -> str:
    """Write an AI change as one commit and return the new head (contract §6.4).

    kind "ai" (M7 plan D11): a generation run's sections, claims and section order.
    Sections left out of `order` are removed with their claims.
    kind "suggestion" (M10): an accepted suggestion. `order` must be None: the order is
    kept and only sections that already exist may change.

    Only `sections/` and `claims/` files may change; nothing is committed if any check
    fails, and a moved head raises StaleHead."""
    version, document = _load(db, user, version_id, lock=True)
    _require_editable(version, user)
    for name, data in files.items():
        _check_ai_file(name, data)
    if (kind == "suggestion") != (order is None):
        raise InvalidInput("A suggestion keeps the section order; an AI run sets it.")

    path = repo_path(repos_dir, document.org_id, document.id)
    current = git_store.read_files(path, git_store.DRAFT)
    current_order = layout.section_order(current[layout.DOCUMENT_FILE])
    changes = dict(files)
    if order is None:
        order = current_order
        if any(_file_key(name) not in order for name in files):
            raise InvalidInput("A suggestion may only change sections that exist.")
    else:
        if len(set(order)) != len(order):
            raise InvalidInput("A section appears twice in the order.")
        for key in current_order:
            if key not in order:
                changes[layout.section_path(key)] = None
                changes[f"claims/{key}.json"] = None
        changes[layout.DOCUMENT_FILE] = layout.with_order(current[layout.DOCUMENT_FILE], order)

    after = {name: data for name, data in {**current, **changes}.items() if data is not None}
    if any(layout.section_path(key) not in after for key in order):
        raise InvalidInput("The order names a section that has no file.")
    written = {key for key in order if files.get(layout.section_path(key)) is not None}
    _check_format(after, only=written)

    new_head = git_store.commit_changes(
        path,
        expected_head=expected_head,
        changes=changes,
        author=git_author(user),
        message=message,
    )
    keys = sorted({_file_key(name) for name in files})
    section_key = keys[0] if kind == "suggestion" and len(keys) == 1 else None
    _record_commit(db, version, user, new_head, kind=kind, section_key=section_key)
    db.commit()
    logger.info("version %s %s commit %s (%d files)", version.id, kind, new_head, len(files))
    return new_head


def _file_key(name: str) -> str:
    """`sections/s-0000aaaa.qmd` or `claims/s-0000aaaa.json` → `s-0000aaaa`."""
    return name.split("/", 1)[1].rsplit(".", 1)[0]


_AI_FILE = re.compile(r"(sections/s-[0-9a-f]{8}\.qmd|claims/s-[0-9a-f]{8}\.json)")


def _check_ai_file(name: str, data: bytes | None) -> None:
    # Pictures and charts are left out until charts are built (M7 plan D14): an asset
    # written here would skip the picture cleaning that uploads go through.
    if not _AI_FILE.fullmatch(name):
        raise InvalidInput("An AI run may only change sections and claims.")
    if data is not None and name.startswith("claims/"):
        try:
            json.loads(data)
        except ValueError as error:
            raise InvalidInput("A claims file is not valid JSON.") from error


# --- workflow ---------------------------------------------------------------


def submit(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID, *, expected_head: str
) -> VersionOut:
    version, document = _load(db, user, version_id, lock=True)
    _require_editable(version, user)
    path = repo_path(repos_dir, document.org_id, document.id)
    # A stale or missing draft is reported by git_store.submit below.
    if git_store.draft_head(path) == expected_head:
        _check_format(git_store.read_files(path, expected_head), only=None)
    try:
        commit_sha = git_store.submit(
            path, version_number=version.number, expected_head=expected_head
        )
    except git_store.NoDraft:
        # An earlier submit may have tagged Git and then failed before the database
        # commit. If the tag is exactly what the caller expected, finish that submit.
        if not git_store.verify_tag(path, version.number, expected_head):
            raise
        commit_sha = expected_head

    _move(db, version, user, "submit")
    version.commit_sha = commit_sha
    version.tag = git_store.tag_name(version.number)
    version.head_sha = None
    version.submitted_at = datetime.now(UTC)
    db.commit()
    logger.info("version %s submitted as %s", version.id, version.tag)
    return get_version(db, repos_dir, user, version_id)


def decide(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID, *, decision: str
) -> VersionOut:
    version, document = _load(db, user, version_id, lock=True)
    if user.role != Role.REVIEWER:
        raise Forbidden("Only a reviewer can approve or return a version.")
    if version.state != VersionState.SUBMITTED:
        raise Conflict("Only a submitted version can be approved or returned.")

    if decision == "return":
        _move(db, version, user, "return_for_changes")
    else:
        path = repo_path(repos_dir, document.org_id, document.id)
        files = git_store.read_files(path, _content_ref(path, version))
        open_gaps = layout.count_gaps(
            [content for name, content in files.items() if name.startswith("sections/")]
        )
        if open_gaps:
            raise Conflict(f"This version has {open_gaps} open gap(s) and cannot be approved.")
        git_store.publish_approved(path, version_number=version.number)
        _supersede_approved(db, user, document.id)
        _move(db, version, user, "approve", open_gaps=open_gaps)
    version.decided_at = datetime.now(UTC)
    db.commit()
    logger.info("version %s %s", version.id, version.state)
    return get_version(db, repos_dir, user, version_id)


def new_draft(db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID) -> VersionOut:
    """Start version N+1 as a Draft from a returned or approved version; history carries over."""
    source, document = _load(db, user, version_id, lock=True)
    if user.role != Role.AUTHOR:
        raise Forbidden("Only an author can start a draft.")
    if not can_start_new_draft(source.state):
        raise Conflict("A new draft can start only from a returned or approved version.")
    if _draft_of(db, user.org_id, document.id) is not None:
        raise Conflict("This document already has a draft.")

    path = repo_path(repos_dir, document.org_id, document.id)
    _content_ref(path, source)  # integrity check before branching from the tag
    head = git_store.start_draft(path, from_version=source.number)

    number = db.scalar(
        select(func.max(DocumentVersion.number)).where(
            DocumentVersion.org_id == user.org_id, DocumentVersion.document_id == document.id
        )
    )
    draft = DocumentVersion(
        org_id=user.org_id,
        document_id=document.id,
        number=number + 1,
        state=VersionState.DRAFT,
        head_sha=head,
        based_on_id=source.id,
        author_id=user.id,
    )
    db.add(draft)
    db.flush()
    _event(db, draft, user, "new_draft", None, VersionState.DRAFT)
    db.commit()
    logger.info("version %s started from %s", draft.id, source.id)
    return get_version(db, repos_dir, user, draft.id)


# --- helpers ----------------------------------------------------------------


def _load(
    db: Session, user: SessionUser, version_id: uuid.UUID, *, lock: bool = False
) -> tuple[DocumentVersion, Document]:
    query = (
        select(DocumentVersion, Document)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(DocumentVersion.id == version_id, DocumentVersion.org_id == user.org_id)
    )
    if lock:
        query = query.with_for_update(of=DocumentVersion)
    row = db.execute(query).first()
    if row is None:
        raise NotFound("Version not found.")
    return row[0], row[1]


def _require_editable(version: DocumentVersion, user: SessionUser) -> None:
    if version.state != VersionState.DRAFT:
        raise Conflict("Only a draft can be changed. Start a new draft to edit this version.")
    if version.author_id != user.id:
        raise Forbidden("Only the author of this draft can change it.")


def _content_ref(path: Path, version: DocumentVersion) -> str:
    """The commit to read: the draft head, or the tag after checking it against the database."""
    if version.state == VersionState.DRAFT:
        head = git_store.draft_head(path)
        if head is None:
            raise IntegrityFailure(f"version {version.id}: draft branch missing")
        return head
    if not version.commit_sha or not git_store.verify_tag(path, version.number, version.commit_sha):
        raise IntegrityFailure(f"version {version.id}: tag does not match commit_sha")
    return version.commit_sha


def _draft_of(db: Session, org_id: uuid.UUID, document_id: uuid.UUID) -> DocumentVersion | None:
    return db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.org_id == org_id,
            DocumentVersion.document_id == document_id,
            DocumentVersion.state == VersionState.DRAFT,
        )
    )


def _supersede_approved(db: Session, user: SessionUser, document_id: uuid.UUID) -> None:
    approved = db.scalar(
        select(DocumentVersion)
        .where(
            DocumentVersion.org_id == user.org_id,
            DocumentVersion.document_id == document_id,
            DocumentVersion.state == VersionState.APPROVED,
        )
        .with_for_update()
    )
    if approved is not None:
        _move(db, approved, user, "supersede")
        db.flush()  # free the "one approved version" slot before the new approval


def _move(db: Session, version: DocumentVersion, user: SessionUser, event: str, **context) -> None:
    from_state = version.state
    move(version, event, **context)
    _event(db, version, user, event, from_state, version.state)


def _event(
    db: Session,
    version: DocumentVersion,
    user: SessionUser,
    event: str,
    from_state: str | None,
    to_state: str,
) -> None:
    db.add(
        VersionEvent(
            org_id=version.org_id,
            version_id=version.id,
            event=event,
            from_state=from_state,
            to_state=to_state,
            user_id=user.id,
        )
    )


def _record_commit(
    db: Session,
    version: DocumentVersion,
    user: SessionUser,
    sha: str,
    *,
    kind: str,
    section_key: str | None,
) -> None:
    version.head_sha = sha
    db.add(
        EditEvent(
            org_id=version.org_id,
            version_id=version.id,
            commit_sha=sha,
            kind=kind,
            section_key=section_key,
            user_id=user.id,
        )
    )


def _check_format(files: dict[str, bytes], *, only: set[str] | None) -> None:
    """Raise FormatProblems unless the sections are in the allowed Markdown profile."""
    problems = format_problems(files, only=only)
    if problems:
        raise FormatProblems(problems)


def format_problems(
    files: dict[str, bytes], *, only: set[str] | None = None
) -> list[format_check.Problem]:
    """The format check's problems with a version's sections ([] if fine). Export calls this
    too, so a version that got into the repo some other way is still checked before render."""
    sections = [
        format_check.Section(key, files.get(layout.section_path(key), b"").decode())
        for key in layout.section_order(files[layout.DOCUMENT_FILE])
    ]
    assets = {name.removeprefix("assets/") for name in files if name.startswith("assets/")}
    pandoc = format_check.find_pandoc(get_settings().pandoc_path)
    return format_check.check(sections, assets=assets, pandoc=pandoc, only=only)


def _order_message(added: list[str], removed_count: int) -> str:
    parts = []
    if added:
        parts.append("added " + ", ".join(added))
    if removed_count:
        parts.append(f"removed {removed_count}")
    return "sections: " + ("; ".join(parts) if parts else "reordered")


def _to_out(
    version: DocumentVersion, document: Document, files: dict[str, bytes], head: str | None
) -> VersionOut:
    sections = []
    for key in layout.section_order(files[layout.DOCUMENT_FILE]):
        source = files.get(layout.section_path(key), b"")
        sections.append(
            SectionOut(key=key, title=layout.section_title(source), source=source.decode())
        )
    return VersionOut(
        id=version.id,
        document_id=document.id,
        title=document.title,
        document_type=document.document_type,
        template_ref=document.template_ref,
        number=version.number,
        state=version.state,
        head_sha=head,
        commit_sha=version.commit_sha,
        tag=version.tag,
        based_on_id=version.based_on_id,
        author_id=version.author_id,
        sections=sections,
        inputs=json.loads(files.get(layout.INPUTS_FILE, b"{}")),
        assets=sorted(name for name in files if name.startswith("assets/")),
    )
