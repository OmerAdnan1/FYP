"""The format check on the API: bad content is refused and nothing is committed."""

import re

import pytest
from fastapi.testclient import TestClient

from app.auth.models import User
from app.versions import service

pytestmark = pytest.mark.usefixtures("pandoc")


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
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


def _order(client: TestClient, version: dict, sections: list[dict]) -> dict:
    response = client.put(
        f"/versions/{version['id']}/order",
        json={"expected_head": version["head_sha"], "sections": sections},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _commit_count(client: TestClient, version: dict) -> int:
    return len(client.get(f"/versions/{version['id']}/history").json())


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("## Intro\n\n```{python}\nimport os\n```", "Code cells"),
        ("## Intro\n\n```{=typst}\n#set page(fill: red)\n```", "Raw typst"),
        ("## Intro\n\n![x](https://evil.example/a.png)", "web pictures"),
        ("## Intro\n\n![x](assets/img-missing.png)", "doesn't exist"),
        ("## Intro\n\n{{< env DATABASE_URL >}}", "isn't allowed"),
        ("## Intro\n\nSee @sec-nowhere.", "points to nothing"),
        ("---\nexecute:\n  enabled: true\n---\n\n## Intro", "settings block"),
    ],
)
def test_save_outside_the_profile_is_422_and_commits_nothing(
    client: TestClient, draft: dict, content: str, expected: str
):
    response = _save(client, draft, content)

    assert response.status_code == 422
    body = response.json()
    assert "Nothing was saved" in body["detail"]
    assert any(expected in problem["message"] for problem in body["problems"])
    assert _commit_count(client, draft) == 1


def test_save_in_the_profile_is_committed(client: TestClient, draft: dict):
    content = (
        "## Introduction {#sec-intro}\n\nSee @sec-intro.\n\n"
        '{{< gap "ISO 27001 certificate not found" >}}\n\nPrice: {{< input price_per_seat >}}\n'
    )

    response = _save(client, draft, content)

    assert response.status_code == 200, response.text
    assert response.json()["sections"][0]["source"] == content


def test_new_section_title_with_a_shortcode_is_422(client: TestClient, draft: dict):
    response = client.put(
        f"/versions/{draft['id']}/order",
        json={
            "expected_head": draft["head_sha"],
            "sections": [{"key": draft["sections"][0]["key"]}, {"title": "{{< env HOME >}}"}],
        },
    )

    assert response.status_code == 422
    assert "isn't allowed" in response.json()["problems"][0]["message"]
    assert _commit_count(client, draft) == 1


def test_document_title_with_a_shortcode_is_422(client: TestClient, alpha_author: User, login):
    login(alpha_author)

    response = client.post(
        "/documents", json={"title": "Bid {{< env DATABASE_URL >}}", "document_type": "tender"}
    )

    assert response.status_code == 422


def test_submit_checks_the_whole_document(client: TestClient, draft: dict):
    intro = draft["sections"][0]["key"]
    version = _order(client, draft, [{"key": intro}, {"title": "Team"}])
    team_id = re.search(r"\{#(sec-[0-9a-f]+)\}", version["sections"][1]["source"]).group(1)
    version = _save(client, version, f"## Introduction\n\nSee @{team_id}.").json()
    # Removing the section a reference points to is allowed while drafting...
    version = _order(client, version, [{"key": intro}])

    response = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": version["head_sha"]}
    )

    # ...but submit checks the whole document.
    assert response.status_code == 422
    assert response.json()["problems"] == [
        {"section": intro, "message": f"@{team_id} points to nothing in this document."}
    ]
    assert client.get(f"/versions/{draft['id']}").json()["state"] == "draft"


def test_missing_pandoc_is_503_and_commits_nothing(client: TestClient, draft: dict, monkeypatch):
    def no_pandoc(configured=None):
        raise service.format_check.PandocUnavailable("not found")

    monkeypatch.setattr(service.format_check, "find_pandoc", no_pandoc)

    response = _save(client, draft, "## Introduction\n\nText.")

    assert response.status_code == 503
    assert _commit_count(client, draft) == 1
