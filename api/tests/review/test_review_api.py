"""Review: anchored comments on a submitted version, and "changes since you last reviewed"."""

import pytest
from fastapi.testclient import TestClient

from app.auth.models import User

pytestmark = pytest.mark.usefixtures("pandoc")  # saves and submits run the format check

TEXT = "## Introduction\n\nWe deliver in six weeks. Prices are fixed.\n"


@pytest.fixture
def submitted(client: TestClient, alpha_author: User, login) -> dict:
    """v1 with TEXT, submitted by the Alpha author."""
    login(alpha_author)
    draft = client.post(
        "/documents", json={"title": "Bid", "document_type": "tender_response"}
    ).json()
    key = draft["sections"][0]["key"]
    saved = client.put(
        f"/versions/{draft['id']}/sections/{key}",
        json={"content": TEXT, "expected_head": draft["head_sha"]},
    ).json()
    response = client.post(
        f"/versions/{saved['id']}/submit", json={"expected_head": saved["head_sha"]}
    )
    assert response.status_code == 200, response.text
    return response.json()


def comment(client: TestClient, version: dict, quote: str = "six weeks", **body):
    start = TEXT.index(quote)
    payload = {
        "section_key": version["sections"][0]["key"],
        "start": start,
        "end": start + len(quote),
        "text": "Can we commit to five?",
        **body,
    }
    return client.post(f"/versions/{version['id']}/comments", json=payload)


# --- comments -----------------------------------------------------------------------------


def test_a_reviewer_comments_on_exact_words(
    client: TestClient, submitted: dict, alpha_reviewer: User, login
):
    login(alpha_reviewer)

    response = comment(client, submitted)

    assert response.status_code == 201, response.text
    listed = client.get(f"/versions/{submitted['id']}/comments").json()
    assert len(listed) == 1
    assert listed[0]["quote"] == "six weeks"  # read from the version's commit
    assert listed[0]["text"] == "Can we commit to five?"
    assert listed[0]["author_name"] == alpha_reviewer.name
    assert listed[0]["resolved"] is False


def test_positions_count_like_the_browser(
    client: TestClient, alpha_author: User, alpha_reviewer: User, login
):
    # "€" is one UTF-16 unit, "𝟓" is two: positions are in UTF-16 units, as in JavaScript.
    login(alpha_author)
    draft = client.post("/documents", json={"title": "Bid", "document_type": "x"}).json()
    key = draft["sections"][0]["key"]
    text = "## Price\n\n𝟓 seats at €40.\n"
    saved = client.put(
        f"/versions/{draft['id']}/sections/{key}",
        json={"content": text, "expected_head": draft["head_sha"]},
    ).json()
    version = client.post(
        f"/versions/{saved['id']}/submit", json={"expected_head": saved["head_sha"]}
    ).json()
    login(alpha_reviewer)
    start = len(text[: text.index("€40")].encode("utf-16-le")) // 2

    client.post(
        f"/versions/{version['id']}/comments",
        json={"section_key": key, "start": start, "end": start + 3, "text": "Check"},
    )

    assert client.get(f"/versions/{version['id']}/comments").json()[0]["quote"] == "€40"


@pytest.mark.parametrize(
    "body",
    [
        {"start": 5, "end": 5},
        {"start": 10, "end": 5},
        {"start": 0, "end": 10_000},
        {"start": -1, "end": 3},
        {"section_key": "s-00000000"},
        {"text": ""},
        {"text": "x" * 2001},
    ],
)
def test_bad_anchors_and_texts_are_refused(
    client: TestClient, submitted: dict, alpha_reviewer: User, login, body: dict
):
    login(alpha_reviewer)

    assert comment(client, submitted, **body).status_code in (404, 422)


def test_a_draft_takes_no_comments(client: TestClient, alpha_author: User, login):
    login(alpha_author)
    draft = client.post("/documents", json={"title": "Bid", "document_type": "x"}).json()

    response = client.post(
        f"/versions/{draft['id']}/comments",
        json={"section_key": draft["sections"][0]["key"], "start": 0, "end": 2, "text": "x"},
    )

    assert response.status_code == 409


def test_a_comment_is_resolved_by_a_person(
    client: TestClient, submitted: dict, alpha_reviewer: User, alpha_author: User, login
):
    login(alpha_reviewer)
    created = comment(client, submitted).json()
    login(alpha_author)

    response = client.post(f"/comments/{created['id']}/resolve")

    assert response.status_code == 200, response.text
    assert response.json()["resolved"] is True
    assert client.get(f"/versions/{submitted['id']}/comments").json()[0]["resolved"] is True


def test_another_org_cannot_read_add_or_resolve_comments(
    client: TestClient, submitted: dict, alpha_reviewer: User, beta_reviewer: User, login
):
    login(alpha_reviewer)
    created = comment(client, submitted).json()
    login(beta_reviewer)

    assert client.get(f"/versions/{submitted['id']}/comments").status_code == 404
    assert comment(client, submitted).status_code == 404
    assert client.post(f"/comments/{created['id']}/resolve").status_code == 404


# --- changes since last reviewed ----------------------------------------------------------


def test_last_reviewed_is_the_version_this_reviewer_last_decided_on(
    client: TestClient, submitted: dict, alpha_author: User, alpha_reviewer: User, login
):
    login(alpha_reviewer)
    assert client.get(f"/versions/{submitted['id']}/last-reviewed").json() == {
        "version_id": None,
        "number": None,
    }
    client.post(f"/versions/{submitted['id']}/decision", json={"decision": "return"})
    login(alpha_author)
    v2 = client.post(f"/versions/{submitted['id']}/new-draft").json()
    v2 = client.post(f"/versions/{v2['id']}/submit", json={"expected_head": v2["head_sha"]})
    v2 = v2.json()
    login(alpha_reviewer)

    response = client.get(f"/versions/{v2['id']}/last-reviewed")

    assert response.json() == {"version_id": submitted["id"], "number": 1}


def test_last_reviewed_is_per_reviewer(
    client: TestClient, submitted: dict, alpha_reviewer: User, login, db, alpha
):
    from app.auth.models import Role

    other = User(org_id=alpha.id, email="r2@alpha.test", name="Other", role=Role.REVIEWER)
    db.add(other)
    db.flush()
    login(alpha_reviewer)
    client.post(f"/versions/{submitted['id']}/decision", json={"decision": "return"})
    login(other)

    assert client.get(f"/versions/{submitted['id']}/last-reviewed").json()["version_id"] is None


def test_last_reviewed_of_another_org_is_404(
    client: TestClient, submitted: dict, beta_reviewer: User, login
):
    login(beta_reviewer)

    assert client.get(f"/versions/{submitted['id']}/last-reviewed").status_code == 404
