"""apply_changes: the one commit an AI run makes to a draft (M7 plan D11, phase 2)."""

import json
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.session import load_session_user
from app.documents import git_store
from app.errors import Conflict, FormatProblems, InvalidInput, NotFound
from app.versions import service
from app.versions.models import EditEvent

pytestmark = pytest.mark.usefixtures("pandoc")

KEY_A = "s-0000aaaa"
KEY_B = "s-0000bbbb"
SECTION_A = b"## Service desk {#sec-0000aaaa}\n\nWe run a service desk.\n"
SECTION_B = b'## Team {#sec-0000bbbb}\n\n{{< gap "Team names are missing" >}}\n'
CLAIMS_A = json.dumps([{"id": "c1", "sentence": "We run a service desk.", "state": "supported"}])


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    response = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": "tender_response"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _apply(db: Session, repos_dir: Path, user: User, draft: dict, **overrides):
    arguments = {
        "files": {
            f"sections/{KEY_A}.qmd": SECTION_A,
            f"sections/{KEY_B}.qmd": SECTION_B,
            f"claims/{KEY_A}.json": CLAIMS_A.encode(),
        },
        "order": [KEY_A, KEY_B],
        "expected_head": draft["head_sha"],
        "message": "ai: first draft",
    }
    arguments.update(overrides)
    return service.apply_changes(
        db, repos_dir, load_session_user(db, user.id), uuid.UUID(draft["id"]), **arguments
    )


def _history(client: TestClient, draft: dict) -> list[str]:
    return [c["message"] for c in client.get(f"/versions/{draft['id']}/history").json()]


def test_sections_claims_and_order_land_in_one_ai_commit(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    new_head = _apply(db, repos_dir, alpha_author, draft)

    version = client.get(f"/versions/{draft['id']}").json()
    assert version["head_sha"] == new_head
    assert [s["key"] for s in version["sections"]] == [KEY_A, KEY_B]
    assert _history(client, draft) == ["ai: first draft", "create: Response to Beta RFP"]
    content = service.content_of(
        db, repos_dir, load_session_user(db, alpha_author.id), uuid.UUID(draft["id"])
    )
    files = git_store.read_files(content.path, content.sha)
    assert json.loads(files[f"claims/{KEY_A}.json"]) == json.loads(CLAIMS_A)
    kinds = db.scalars(
        select(EditEvent.kind).where(EditEvent.version_id == uuid.UUID(draft["id"]))
    ).all()
    assert "ai" in kinds


def test_the_old_sections_are_removed_when_the_order_replaces_them(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    old_key = draft["sections"][0]["key"]

    _apply(
        db,
        repos_dir,
        alpha_author,
        draft,
        files={**_default_files(), f"sections/{old_key}.qmd": None},
    )

    version = client.get(f"/versions/{draft['id']}").json()
    assert old_key not in [s["key"] for s in version["sections"]]


def _default_files() -> dict[str, bytes | None]:
    return {
        f"sections/{KEY_A}.qmd": SECTION_A,
        f"sections/{KEY_B}.qmd": SECTION_B,
    }


@pytest.mark.parametrize(
    "path",
    [
        "document.qmd",
        "_quarto.yml",
        "data/inputs.json",
        "assets/chart.png",  # charts come later (plan D14)
        "_extensions/quorum/x.lua",
        "sections/../_quarto.yml",
        "sections/intro.qmd",
        f"claims/{KEY_A}.txt",
    ],
)
def test_a_path_outside_sections_and_claims_is_refused(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict, path: str
):
    with pytest.raises(InvalidInput):
        _apply(db, repos_dir, alpha_author, draft, files={**_default_files(), path: b"x"})

    assert _history(client, draft) == ["create: Response to Beta RFP"]


def test_a_stale_head_is_refused_and_nothing_is_committed(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    with pytest.raises(git_store.StaleHead):
        _apply(db, repos_dir, alpha_author, draft, expected_head="0" * 40)

    assert _history(client, draft) == ["create: Response to Beta RFP"]


def test_an_order_naming_a_section_with_no_file_is_refused(
    db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    with pytest.raises(InvalidInput):
        _apply(db, repos_dir, alpha_author, draft, order=[KEY_A, KEY_B, "s-0000cccc"])


def test_a_section_outside_the_format_is_refused(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    bad = b"## Service desk {#sec-0000aaaa}\n\n<script>alert(1)</script>\n"

    with pytest.raises(FormatProblems):
        _apply(
            db,
            repos_dir,
            alpha_author,
            draft,
            files={**_default_files(), f"sections/{KEY_A}.qmd": bad},
        )

    assert _history(client, draft) == ["create: Response to Beta RFP"]


def test_a_claims_file_that_is_not_json_is_refused(
    db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    with pytest.raises(InvalidInput):
        _apply(
            db,
            repos_dir,
            alpha_author,
            draft,
            files={**_default_files(), f"claims/{KEY_A}.json": b"{"},
        )


def test_another_organization_cannot_apply_changes(
    db: Session, repos_dir: Path, beta_author: User, draft: dict
):
    with pytest.raises(NotFound):
        _apply(db, repos_dir, beta_author, draft)


def test_a_submitted_version_cannot_be_changed(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    response = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
    )
    assert response.status_code == 200, response.text

    with pytest.raises(Conflict):
        _apply(db, repos_dir, alpha_author, draft)


# --- M10: a `suggestion` commit changes one section and keeps the order ------------------


def test_a_suggestion_commit_keeps_the_order_and_the_other_sections(
    client: TestClient, db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    head = _apply(db, repos_dir, alpha_author, draft)
    new_a = b"## Service desk {#sec-0000aaaa}\n\nWe staff a service desk.\n"

    new_head = _apply(
        db,
        repos_dir,
        alpha_author,
        draft,
        files={f"sections/{KEY_A}.qmd": new_a},
        order=None,
        expected_head=head,
        message="suggestion accepted: 1234",
        kind="suggestion",
    )

    version = client.get(f"/versions/{draft['id']}").json()
    assert [s["key"] for s in version["sections"]] == [KEY_A, KEY_B]
    content = service.content_of(
        db, repos_dir, load_session_user(db, alpha_author.id), uuid.UUID(draft["id"])
    )
    files = git_store.read_files(content.path, new_head)
    assert files[f"sections/{KEY_A}.qmd"] == new_a
    assert files[f"sections/{KEY_B}.qmd"] == SECTION_B
    assert f"claims/{KEY_A}.json" in files
    assert _history(client, draft)[0] == "suggestion accepted: 1234"
    # now() is the same inside one test transaction, so pick the event by its kind.
    events = db.scalars(
        select(EditEvent).where(
            EditEvent.version_id == uuid.UUID(draft["id"]), EditEvent.kind == "suggestion"
        )
    ).all()
    assert [e.section_key for e in events] == [KEY_A]


def test_a_suggestion_may_not_add_a_section(
    db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    head = _apply(db, repos_dir, alpha_author, draft)
    new = b"## New {#sec-0000cccc}\n\nWe are new.\n"

    with pytest.raises(InvalidInput):
        _apply(
            db,
            repos_dir,
            alpha_author,
            draft,
            files={"sections/s-0000cccc.qmd": new},
            order=None,
            expected_head=head,
            message="suggestion accepted: 1",
            kind="suggestion",
        )


def test_a_suggestion_needs_a_kept_order(
    db: Session, repos_dir: Path, alpha_author: User, draft: dict
):
    head = _apply(db, repos_dir, alpha_author, draft)

    with pytest.raises(InvalidInput):
        _apply(
            db,
            repos_dir,
            alpha_author,
            draft,
            files={f"sections/{KEY_A}.qmd": SECTION_A},
            order=[KEY_A],
            expected_head=head,
            message="suggestion accepted: 1",
            kind="suggestion",
        )
