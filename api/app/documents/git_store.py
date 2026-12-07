"""One bare Git repo per document: the only code that touches document repos.

Layout of refs:
- `refs/heads/draft`: the editable draft. One commit per save.
- `refs/tags/v{N}`: a submitted version. A tag is created once and never moved (rule 2).
- `refs/heads/main`: the approved version, and nothing else. It moves only when a reviewer
  approves a version, so edits never reach `main` until a person approved them.

Callers build the repo path from the database row (`{org_id}/{document_id}.git`),
never from request input, and hold a database lock on the version row while
saving, so two saves to the same draft never race between the head check and
the branch update below.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import pygit2
from pygit2.enums import FileMode

DRAFT = "draft"
_DRAFT_REF = "refs/heads/draft"
_MAIN_REF = "refs/heads/main"
_EMAIL_DOMAIN = "users.quorum.invalid"  # commit emails carry the user id, not a real address


class GitStoreError(Exception):
    """Base class for errors callers can map to HTTP responses."""


class RepoExists(GitStoreError):
    pass


class NotFound(GitStoreError):
    pass


class NoDraft(GitStoreError):
    pass


class DraftExists(GitStoreError):
    pass


class StaleHead(GitStoreError):
    """The draft moved on since the caller loaded it (HTTP 409)."""


class TagExists(GitStoreError):
    pass


@dataclass(frozen=True)
class Author:
    user_id: str
    name: str


@dataclass(frozen=True)
class CommitInfo:
    sha: str
    message: str
    author_id: str
    author_name: str
    committed_at: datetime


def tag_name(version_number: int) -> str:
    return f"v{version_number}"


def create_repo(path: Path, files: dict[str, bytes], *, author: Author, message: str) -> str:
    """Create the bare repo with a first commit on `draft`. Returns the commit SHA."""
    if path.exists():
        raise RepoExists(str(path))
    _check_paths(files)
    path.parent.mkdir(parents=True, exist_ok=True)
    repo = pygit2.init_repository(str(path), bare=True)
    tree = _write_tree(repo, pygit2.Index(), files)
    signature = _signature(author)
    commit_id = repo.create_commit(_DRAFT_REF, signature, signature, message, tree, [])
    # HEAD of a new repo points to master; point it at draft so tools show the right branch.
    repo.set_head(_DRAFT_REF)
    return str(commit_id)


def draft_head(path: Path) -> str | None:
    """SHA of the draft head, or None when there is no draft."""
    ref = _open(path).references.get(_DRAFT_REF)
    return str(ref.target) if ref else None


def commit_changes(
    path: Path,
    *,
    expected_head: str,
    changes: dict[str, bytes | None],
    author: Author,
    message: str,
) -> str:
    """Commit file changes to the draft (None deletes a file). Returns the new SHA."""
    _check_paths(changes)
    repo = _open(path)
    ref = repo.references.get(_DRAFT_REF)
    if ref is None:
        raise NoDraft(str(path))
    if str(ref.target) != expected_head:
        raise StaleHead(expected_head)

    parent = repo[ref.target].peel(pygit2.Commit)
    index = pygit2.Index()
    index.read_tree(parent.tree)
    to_write = {}
    for file_path, content in changes.items():
        if content is None:
            if file_path in index:
                index.remove(file_path)
        else:
            to_write[file_path] = content
    tree = _write_tree(repo, index, to_write)

    signature = _signature(author)
    commit_id = repo.create_commit(None, signature, signature, message, tree, [parent.id])
    ref.set_target(commit_id, f"commit: {message}")
    return str(commit_id)


def read_files(path: Path, ref: str) -> dict[str, bytes]:
    """All files at a ref (`draft`, `v1`) or commit SHA, keyed by path."""
    commit = _resolve(_open(path), ref)
    files: dict[str, bytes] = {}
    _collect_files(commit.tree, PurePosixPath(), files)
    return files


def history(path: Path, ref: str) -> list[CommitInfo]:
    """Commits reachable from a ref, newest first."""
    repo = _open(path)
    commit = _resolve(repo, ref)
    return [_commit_info(c) for c in repo.walk(commit.id)]


def submit(path: Path, *, version_number: int, expected_head: str) -> str:
    """Tag the draft head as `v{N}` and delete the draft branch. Returns the tagged SHA."""
    repo = _open(path)
    ref = repo.references.get(_DRAFT_REF)
    if ref is None:
        raise NoDraft(str(path))
    if str(ref.target) != expected_head:
        raise StaleHead(expected_head)
    tag_ref = f"refs/tags/{tag_name(version_number)}"
    if repo.references.get(tag_ref) is not None:
        raise TagExists(tag_name(version_number))

    repo.references.create(tag_ref, ref.target)
    repo.references.delete(_DRAFT_REF)
    return expected_head


def start_draft(path: Path, *, from_version: int) -> str:
    """Create the draft branch at tag `v{N}`; history carries over. Returns its SHA."""
    repo = _open(path)
    if repo.references.get(_DRAFT_REF) is not None:
        raise DraftExists(str(path))
    target = tag_target(path, from_version)
    if target is None:
        raise NotFound(tag_name(from_version))
    repo.references.create(_DRAFT_REF, target)
    return target


def publish_approved(path: Path, *, version_number: int) -> str:
    """Point `main` at tag `v{N}`, the version a reviewer just approved. Returns its SHA.

    `main` is set, not merged: it always equals the one approved version, even when that
    version was drafted from an older one. Safe to repeat.
    """
    repo = _open(path)
    target = tag_target(path, version_number)
    if target is None:
        raise NotFound(tag_name(version_number))
    repo.references.create(_MAIN_REF, target, force=True)
    # Tools that open the repo show the approved document by default.
    repo.set_head(_MAIN_REF)
    return target


def approved_head(path: Path) -> str | None:
    """SHA that `main` points to, or None before anything was approved."""
    ref = _open(path).references.get(_MAIN_REF)
    return str(ref.target) if ref else None


def tag_target(path: Path, version_number: int) -> str | None:
    ref = _open(path).references.get(f"refs/tags/{tag_name(version_number)}")
    return str(ref.target) if ref else None


def verify_tag(path: Path, version_number: int, expected_sha: str) -> bool:
    """True when tag `v{N}` points to the SHA recorded in PostgreSQL."""
    return tag_target(path, version_number) == expected_sha


def version_tags(path: Path) -> dict[int, str]:
    """Every `v{N}` tag in the repo: version number → SHA."""
    repo = _open(path)
    tags = {}
    for name in repo.references:
        number = name.removeprefix("refs/tags/v")
        if name.startswith("refs/tags/v") and number.isdigit():
            tags[int(number)] = str(repo.references[name].target)
    return tags


def undo_submit(path: Path, *, version_number: int) -> str:
    """Put a failed submit back: the draft branch returns at tag `v{N}`, and the tag goes.

    Only for a submit whose database commit never happened (the nightly reconcile checks
    that under a row lock). Returns the draft head.
    """
    repo = _open(path)
    if repo.references.get(_DRAFT_REF) is not None:
        raise DraftExists(str(path))
    target = tag_target(path, version_number)
    if target is None:
        raise NotFound(tag_name(version_number))
    repo.references.create(_DRAFT_REF, target)
    repo.references.delete(f"refs/tags/{tag_name(version_number)}")
    return target


# --- helpers ---------------------------------------------------------------


def _open(path: Path) -> pygit2.Repository:
    if not path.is_dir():
        raise NotFound(str(path))
    return pygit2.Repository(str(path))


def _resolve(repo: pygit2.Repository, ref: str) -> pygit2.Commit:
    for name in (f"refs/heads/{ref}", f"refs/tags/{ref}"):
        found = repo.references.get(name)
        if found is not None:
            return found.peel(pygit2.Commit)
    try:
        return repo.revparse_single(ref).peel(pygit2.Commit)
    except (KeyError, ValueError, pygit2.InvalidSpecError) as error:
        raise NotFound(ref) from error


def _check_paths(files: dict[str, bytes | None]) -> None:
    """Allow only plain relative paths, so nothing can escape the document folder."""
    for file_path in files:
        parts = PurePosixPath(file_path).parts
        unsafe = (
            not file_path
            or "\\" in file_path
            or file_path.startswith("/")
            or any(part in ("..", ".", "") for part in parts)
        )
        if unsafe:
            raise ValueError(f"unsafe file path: {file_path!r}")


def _write_tree(
    repo: pygit2.Repository, index: pygit2.Index, files: dict[str, bytes]
) -> pygit2.Oid:
    for file_path, content in files.items():
        blob_id = repo.create_blob(content)
        index.add(pygit2.IndexEntry(file_path, blob_id, FileMode.BLOB))
    return index.write_tree(repo)


def _collect_files(tree: pygit2.Tree, prefix: PurePosixPath, out: dict[str, bytes]) -> None:
    for entry in tree:
        entry_path = prefix / entry.name
        if isinstance(entry, pygit2.Tree):
            _collect_files(entry, entry_path, out)
        else:
            out[entry_path.as_posix()] = entry.data


def _signature(author: Author) -> pygit2.Signature:
    return pygit2.Signature(author.name, f"{author.user_id}@{_EMAIL_DOMAIN}")


def _commit_info(commit: pygit2.Commit) -> CommitInfo:
    return CommitInfo(
        sha=str(commit.id),
        message=commit.message,
        author_id=commit.author.email.removesuffix(f"@{_EMAIL_DOMAIN}"),
        author_name=commit.author.name,
        committed_at=datetime.fromtimestamp(commit.commit_time, tz=UTC),
    )
