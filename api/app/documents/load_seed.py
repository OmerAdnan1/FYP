"""Load a seed document folder into the app as a new draft, for demos and manual testing.

It uses the same services as the routes, as a seeded user: every section save runs the
format check and becomes a Git commit, so the draft has a real history and can be
exported, submitted and reviewed in the web app. Synthetic seed data only (seed/README).

Run from `api/` (the seed users must exist: `uv run python -m app.auth.seed`):

    uv run python -m app.documents.load_seed ../seed/documents/alpha-managed-services

What is not copied: the subtitle (Quorum writes the front matter of a new document), and
inputs without a value (they stay INPUT NEEDED, as in the folder).
"""

import argparse
import json
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.session import SessionUser, load_session_user
from app.config import get_repos_dir
from app.db import SessionLocal
from app.documents import layout
from app.documents.service import create_document
from app.errors import FormatProblems
from app.export import quarto
from app.versions import service as versions
from app.versions.schemas import InputIn, OrderItem, VersionOut

_FRONT_MATTER_LINE = re.compile(r"^\s*(title|document_type):\s*(.+?)\s*$", re.MULTILINE)


def load(db: Session, repos_dir: Path, user: SessionUser, folder: Path) -> VersionOut:
    files = quarto.read_folder(folder)
    keys = layout.section_order(files[layout.DOCUMENT_FILE])
    sources = {key: files[layout.section_path(key)].decode() for key in keys}
    meta = _front_matter_values(files[layout.DOCUMENT_FILE])

    draft = create_document(
        db, repos_dir, user, title=meta["title"], document_type=meta["document_type"]
    )

    # Pictures first, so the sections can point at the names the app gives them.
    for name, data in files.items():
        if name.startswith("assets/"):
            asset = versions.upload_asset(
                db, repos_dir, user, draft.id, data=data, expected_head=draft.head_sha
            )
            draft = asset.version
            new_path = f"assets/{asset.name}"
            sources = {key: text.replace(name, new_path) for key, text in sources.items()}

    # One empty section per seed section, in order; this also removes the starter section.
    titles = [layout.section_title(files[layout.section_path(key)]) for key in keys]
    draft = versions.set_order(
        db,
        repos_dir,
        user,
        draft.id,
        items=[OrderItem(title=title) for title in titles],
        expected_head=draft.head_sha,
    )
    new_keys = dict(zip(keys, (section.key for section in draft.sections), strict=True))

    draft = _save_sections(db, repos_dir, user, draft, sources, new_keys)

    inputs = json.loads(files.get(layout.INPUTS_FILE, b"{}"))
    for key, supplied in inputs.items():
        if supplied.get("value") is None:
            continue  # stays INPUT NEEDED
        draft = versions.set_input(
            db,
            repos_dir,
            user,
            draft.id,
            key=key,
            body=InputIn(
                value=supplied["value"],
                unit=supplied.get("unit"),
                source_note=supplied["source_note"],
                expected_head=draft.head_sha,
            ),
        )
    return draft


def _save_sections(
    db: Session,
    repos_dir: Path,
    user: SessionUser,
    draft: VersionOut,
    sources: dict[str, str],
    new_keys: dict[str, str],
) -> VersionOut:
    """Save every section. A save checks cross-references against the whole draft, so a
    section that points at one not saved yet waits for the next round."""
    waiting = list(sources)
    while waiting:
        still_waiting = []
        last_error: FormatProblems | None = None
        for key in waiting:
            try:
                draft = versions.save_section(
                    db,
                    repos_dir,
                    user,
                    draft.id,
                    key=new_keys[key],
                    content=sources[key],
                    expected_head=draft.head_sha,
                )
            except FormatProblems as error:
                db.rollback()
                still_waiting.append(key)
                last_error = error
        if len(still_waiting) == len(waiting):
            # Nothing could be saved this round: a real format problem, not an order one.
            raise last_error
        waiting = still_waiting
    return draft


def read_title(folder: Path) -> str:
    return _front_matter_values((folder / layout.DOCUMENT_FILE).read_bytes())["title"]


def section_titles(folder: Path) -> list[str]:
    document = (folder / layout.DOCUMENT_FILE).read_bytes()
    return [
        layout.section_title((folder / layout.section_path(key)).read_bytes())
        for key in layout.section_order(document)
    ]


def _front_matter_values(document: bytes) -> dict[str, str]:
    """`title` and `document_type` from document.qmd (Quorum writes titles as JSON strings)."""
    values = {}
    for name, value in _FRONT_MATTER_LINE.findall(document.decode()):
        values.setdefault(name, json.loads(value) if value.startswith('"') else value)
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description="Load a seed document folder as a draft.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--user", default="author@alpha.example", help="a seeded author's email")
    arguments = parser.parse_args()

    with SessionLocal() as db:
        user_id = db.scalar(select(User.id).where(User.email == arguments.user))
        user = load_session_user(db, user_id) if user_id else None
        if user is None:
            raise SystemExit(f"No user {arguments.user}: run `python -m app.auth.seed` first.")
        draft = load(db, get_repos_dir(), user, arguments.folder)
    print(f"Loaded '{draft.title}' as draft v{draft.number}: version {draft.id}")
    print(f"Open it in the web app at /documents/versions/{draft.id}")


if __name__ == "__main__":
    main()
