"""Version control through the API: create, save, order, submit, decide, new draft."""

from pathlib import Path

import pygit2
import pytest
from fastapi.testclient import TestClient

from app.auth.models import User
from app.documents import git_store

# Saves and submits run the format check.
pytestmark = pytest.mark.usefixtures("pandoc")


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    """A new document's v1 draft, created by the Alpha author (who stays logged in)."""
    login(alpha_author)
    response = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": "tender_response"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _save(client: TestClient, version: dict, text: str, key: str | None = None):
    key = key or version["sections"][0]["key"]
    return client.put(
        f"/versions/{version['id']}/sections/{key}",
        json={"content": text, "expected_head": version["head_sha"]},
    )


def _submit(client: TestClient, version: dict) -> dict:
    response = client.post(
        f"/versions/{version['id']}/submit", json={"expected_head": version["head_sha"]}
    )
    assert response.status_code == 200, response.text
    return response.json()


def _decide(client: TestClient, version_id: str, decision: str):
    return client.post(f"/versions/{version_id}/decision", json={"decision": decision})


# --- create and read ---------------------------------------------------------


def test_author_creates_a_document_as_a_v1_draft(client: TestClient, draft: dict):
    assert draft["number"] == 1
    assert draft["state"] == "draft"
    assert draft["title"] == "Response to Beta RFP"
    assert len(draft["head_sha"]) == 40
    assert [s["title"] for s in draft["sections"]] == ["Introduction"]

    history = client.get(f"/versions/{draft['id']}/history").json()
    assert [c["message"] for c in history] == ["create: Response to Beta RFP"]


def test_reviewer_cannot_create_a_document(client: TestClient, alpha_reviewer: User, login):
    login(alpha_reviewer)

    response = client.post("/documents", json={"title": "X", "document_type": "proposal"})

    assert response.status_code == 403


def test_creating_needs_a_login(client: TestClient):
    response = client.post("/documents", json={"title": "X", "document_type": "proposal"})

    assert response.status_code == 401


def test_invalid_document_type_is_422(client: TestClient, alpha_author: User, login):
    login(alpha_author)

    response = client.post("/documents", json={"title": "X", "document_type": "../etc"})

    assert response.status_code == 422


def test_documents_are_listed_with_their_versions(client: TestClient, draft: dict):
    documents = client.get("/documents").json()

    assert [d["title"] for d in documents] == ["Response to Beta RFP"]
    assert documents[0]["versions"][0]["id"] == draft["id"]


# --- saving -----------------------------------------------------------------


def test_every_save_is_a_commit(client: TestClient, draft: dict):
    version = draft
    for number in range(1, 6):
        response = _save(client, version, f"## Introduction\n\nEdit {number}\n")
        assert response.status_code == 200, response.text
        version = response.json()

    assert version["sections"][0]["source"] == "## Introduction\n\nEdit 5\n"
    history = client.get(f"/versions/{draft['id']}/history").json()
    assert len(history) == 6
    assert history[0]["message"] == "edit: Introduction"


def test_save_with_a_stale_head_is_409_and_changes_nothing(client: TestClient, draft: dict):
    assert _save(client, draft, "## Introduction\n\nFirst\n").status_code == 200

    response = _save(client, draft, "## Introduction\n\nSecond\n")  # still the old head

    assert response.status_code == 409
    source = client.get(f"/versions/{draft['id']}").json()["sections"][0]["source"]
    assert source == "## Introduction\n\nFirst\n"


def test_saving_an_unknown_section_is_404(client: TestClient, draft: dict):
    assert _save(client, draft, "x", key="s-0badc0de").status_code == 404


def test_only_the_draft_author_can_save(
    client: TestClient, draft: dict, alpha_reviewer: User, login
):
    login(alpha_reviewer)

    assert _save(client, draft, "## Hijack\n").status_code == 403


def test_oversized_section_is_rejected(client: TestClient, draft: dict):
    assert _save(client, draft, "x" * 300_000).status_code == 422


# --- section order ----------------------------------------------------------


def test_sections_are_added_reordered_and_removed(client: TestClient, draft: dict):
    intro = draft["sections"][0]["key"]
    response = client.put(
        f"/versions/{draft['id']}/order",
        json={
            "expected_head": draft["head_sha"],
            "sections": [{"title": "Timeline"}, {"key": intro}, {"title": "Team"}],
        },
    )
    assert response.status_code == 200, response.text
    version = response.json()
    assert [s["title"] for s in version["sections"]] == ["Timeline", "Introduction", "Team"]

    team = version["sections"][2]["key"]
    response = client.put(
        f"/versions/{draft['id']}/order",
        json={"expected_head": version["head_sha"], "sections": [{"key": team}, {"key": intro}]},
    )

    assert response.status_code == 200, response.text
    assert [s["title"] for s in response.json()["sections"]] == ["Team", "Introduction"]


def test_order_with_an_unknown_or_repeated_key_is_422(client: TestClient, draft: dict):
    intro = draft["sections"][0]["key"]
    for sections in ([{"key": "s-0badc0de"}], [{"key": intro}, {"key": intro}], []):
        response = client.put(
            f"/versions/{draft['id']}/order",
            json={"expected_head": draft["head_sha"], "sections": sections},
        )
        assert response.status_code == 422, sections


# --- submit, decide, new draft ----------------------------------------------


def test_submit_tags_v1_and_freezes_it(client: TestClient, draft: dict):
    submitted = _submit(client, draft)

    assert submitted["state"] == "submitted"
    assert submitted["tag"] == "v1"
    assert submitted["commit_sha"] == draft["head_sha"]
    assert submitted["head_sha"] is None
    assert _save(client, draft, "## Changed\n").status_code == 409


def test_reviewer_approves_and_returns(
    client: TestClient, draft: dict, alpha_reviewer: User, login
):
    _submit(client, draft)
    login(alpha_reviewer)

    response = _decide(client, draft["id"], "approve")

    assert response.status_code == 200, response.text
    assert response.json()["state"] == "approved"


def test_reviewer_returns_for_changes(client: TestClient, draft: dict, alpha_reviewer, login):
    _submit(client, draft)
    login(alpha_reviewer)

    response = _decide(client, draft["id"], "return")

    assert response.json()["state"] == "returned"


def test_author_cannot_decide(client: TestClient, draft: dict):
    _submit(client, draft)

    assert _decide(client, draft["id"], "approve").status_code == 403


def test_deciding_on_a_draft_is_409(client: TestClient, draft: dict, alpha_reviewer, login):
    login(alpha_reviewer)

    assert _decide(client, draft["id"], "approve").status_code == 409


def test_a_version_with_a_gap_cannot_be_approved(
    client: TestClient, draft: dict, alpha_reviewer: User, login
):
    saved = _save(client, draft, '## Intro\n\n{{< gap "ISO 27001 certificate not found" >}}\n')
    _submit(client, saved.json())
    login(alpha_reviewer)

    response = _decide(client, draft["id"], "approve")

    assert response.status_code == 409
    assert "gap" in response.json()["detail"].lower()


def test_new_draft_from_a_returned_version_keeps_history(
    client: TestClient, draft: dict, alpha_author: User, alpha_reviewer: User, login
):
    v1 = _submit(client, _save(client, draft, "## Introduction\n\nv1 text\n").json())
    login(alpha_reviewer)
    _decide(client, v1["id"], "return")
    login(alpha_author)

    response = client.post(f"/versions/{v1['id']}/new-draft")

    assert response.status_code == 201, response.text
    v2 = response.json()
    assert v2["number"] == 2
    assert v2["state"] == "draft"
    assert v2["based_on_id"] == v1["id"]
    assert v2["head_sha"] == v1["commit_sha"]
    _save(client, v2, "## Introduction\n\nv2 text\n")
    history = client.get(f"/versions/{v2['id']}/history").json()
    assert [c["message"] for c in history][-2:] == [
        "edit: Introduction",
        "create: Response to Beta RFP",
    ]
    # v1 is unchanged.
    v1_now = client.get(f"/versions/{v1['id']}").json()
    assert v1_now["sections"][0]["source"] == "## Introduction\n\nv1 text\n"


def test_only_one_draft_per_document(
    client: TestClient, draft: dict, alpha_author: User, alpha_reviewer: User, login
):
    v1 = _submit(client, draft)
    login(alpha_reviewer)
    _decide(client, v1["id"], "return")
    login(alpha_author)
    assert client.post(f"/versions/{v1['id']}/new-draft").status_code == 201

    assert client.post(f"/versions/{v1['id']}/new-draft").status_code == 409


@pytest.mark.parametrize("submit_first", [False, True])
def test_new_draft_needs_a_returned_or_approved_version(
    client: TestClient, draft: dict, submit_first: bool
):
    if submit_first:
        _submit(client, draft)

    assert client.post(f"/versions/{draft['id']}/new-draft").status_code == 409


def test_approving_v2_supersedes_approved_v1(
    client: TestClient, draft: dict, alpha_author: User, alpha_reviewer: User, login
):
    v1 = _submit(client, draft)
    login(alpha_reviewer)
    _decide(client, v1["id"], "approve")
    login(alpha_author)
    v2 = client.post(f"/versions/{v1['id']}/new-draft").json()
    v2 = _submit(client, _save(client, v2, "## Introduction\n\nBetter\n").json())
    login(alpha_reviewer)

    assert _decide(client, v2["id"], "approve").json()["state"] == "approved"

    assert client.get(f"/versions/{v1['id']}").json()["state"] == "superseded"
    assert v2["tag"] == "v2"


def test_main_holds_only_the_approved_version(
    client: TestClient,
    draft: dict,
    repos_dir: Path,
    alpha_author: User,
    alpha_reviewer: User,
    login,
):
    repo = repos_dir / str(alpha_author.org_id) / f"{draft['document_id']}.git"
    v1 = _submit(client, _save(client, draft, "## Introduction\n\nFirst\n").json())
    login(alpha_reviewer)
    _decide(client, v1["id"], "return")
    assert git_store.approved_head(repo) is None  # returned: main untouched

    login(alpha_author)
    v2 = client.post(f"/versions/{v1['id']}/new-draft").json()
    v2 = _submit(client, _save(client, v2, "## Introduction\n\nSecond\n").json())
    login(alpha_reviewer)
    _decide(client, v2["id"], "approve")
    assert git_store.approved_head(repo) == v2["commit_sha"]

    login(alpha_author)
    v3 = client.post(f"/versions/{v2['id']}/new-draft").json()
    _save(client, v3, "## Introduction\n\nUnapproved edit\n")
    assert git_store.approved_head(repo) == v2["commit_sha"]  # edits never reach main


# --- integrity and organization isolation -----------------------------------


def test_a_moved_tag_is_reported_not_served(
    client: TestClient, draft: dict, repos_dir: Path, alpha_author: User
):
    submitted = _submit(client, draft)
    repo_path = repos_dir / str(alpha_author.org_id) / f"{draft['document_id']}.git"
    repo = pygit2.Repository(str(repo_path))
    # Someone moves the tag behind Quorum's back.
    tree = repo[submitted["commit_sha"]].peel(pygit2.Commit).tree_id
    who = pygit2.Signature("Tamper", "tamper@example.invalid")
    other = repo.create_commit(None, who, who, "tamper", tree, [])
    repo.references.create("refs/tags/v1", other, force=True)

    assert client.get(f"/versions/{draft['id']}").status_code == 500


def test_another_org_cannot_see_or_change_a_version(
    client: TestClient, draft: dict, beta_author: User, login
):
    login(beta_author)

    assert client.get(f"/versions/{draft['id']}").status_code == 404
    assert client.get(f"/versions/{draft['id']}/history").status_code == 404
    assert _save(client, draft, "## Beta was here\n").status_code == 404
    assert (
        client.post(
            f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
        ).status_code
        == 404
    )
    assert client.post(f"/versions/{draft['id']}/new-draft").status_code == 404
    assert client.get("/documents").json() == []


def test_another_orgs_reviewer_cannot_decide(
    client: TestClient, draft: dict, beta_reviewer: User, login
):
    _submit(client, draft)
    login(beta_reviewer)

    assert _decide(client, draft["id"], "approve").status_code == 404
