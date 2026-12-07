"""Compare through the API: any two versions of one document, in the caller's organization."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.auth.models import User

pytestmark = pytest.mark.usefixtures("pandoc")  # saves run the format check


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    response = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": "tender_response"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def save(client: TestClient, version: dict, text: str) -> dict:
    key = version["sections"][0]["key"]
    response = client.put(
        f"/versions/{version['id']}/sections/{key}",
        json={"content": text, "expected_head": version["head_sha"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def v1_and_v2(client, draft, alpha_author, alpha_reviewer, login) -> tuple[dict, dict]:
    """v1 submitted and returned; v2 a draft with one section edited and one added."""
    v1 = save(client, draft, "## Introduction\n\nWe deliver in six weeks.\n")
    v1 = client.post(f"/versions/{v1['id']}/submit", json={"expected_head": v1["head_sha"]})
    v1 = v1.json()
    login(alpha_reviewer)
    client.post(f"/versions/{v1['id']}/decision", json={"decision": "return"})
    login(alpha_author)
    v2 = client.post(f"/versions/{v1['id']}/new-draft").json()
    v2 = save(client, v2, "## Introduction\n\nWe deliver in eight weeks.\n")
    intro = v2["sections"][0]["key"]
    v2 = client.put(
        f"/versions/{v2['id']}/order",
        json={"expected_head": v2["head_sha"], "sections": [{"key": intro}, {"title": "Team"}]},
    ).json()
    return v1, v2


def test_compare_lists_the_changes_between_two_versions(client: TestClient, v1_and_v2):
    v1, v2 = v1_and_v2

    response = client.get(f"/versions/{v1['id']}/compare/{v2['id']}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["before"]["number"], body["after"]["number"]) == (1, 2)
    assert body["before"]["sha"] == v1["commit_sha"]
    assert body["after"]["sha"] == v2["head_sha"]
    intro, team = body["sections"]
    assert intro["status"] == "edited"
    assert "six weeks" in intro["before"] and "eight weeks" in intro["after"]
    assert (team["status"], team["title_after"]) == ("added", "Team")


def test_a_version_compared_with_itself_has_no_changes(client: TestClient, draft: dict):
    body = client.get(f"/versions/{draft['id']}/compare/{draft['id']}").json()

    assert [s["status"] for s in body["sections"]] == ["unchanged"]


def test_versions_of_different_documents_cannot_be_compared(client: TestClient, draft: dict):
    other = client.post("/documents", json={"title": "Other", "document_type": "proposal"}).json()

    response = client.get(f"/versions/{draft['id']}/compare/{other['id']}")

    assert response.status_code == 422


def test_a_reviewer_can_compare(client: TestClient, v1_and_v2, alpha_reviewer: User, login):
    v1, v2 = v1_and_v2
    login(alpha_reviewer)

    assert client.get(f"/versions/{v1['id']}/compare/{v2['id']}").status_code == 200


def test_another_org_cannot_compare(client: TestClient, v1_and_v2, beta_author: User, login):
    v1, v2 = v1_and_v2
    login(beta_author)

    assert client.get(f"/versions/{v1['id']}/compare/{v2['id']}").status_code == 404


def test_compare_needs_a_login(client: TestClient, draft: dict):
    client.cookies.clear()

    assert client.get(f"/versions/{draft['id']}/compare/{draft['id']}").status_code == 401


def _png(colour: str) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (40, 20), colour).save(output, "PNG")
    return output.getvalue()


def _upload(client: TestClient, version: dict, colour: str) -> dict:
    response = client.post(
        f"/versions/{version['id']}/assets",
        files={"file": ("plan.png", _png(colour), "image/png")},
        data={"expected_head": version["head_sha"]},
    )
    assert response.status_code == 201, response.text
    return response.json()


PLAN = """## Plan

| Phase | Weeks |
|-------|------:|
| Set up | {weeks} |

: Onboarding plan {{#tbl-plan}}

![Approach](assets/{picture}){{#fig-approach}}

Price {{{{< input price_per_seat >}}}} for {seats} seats. {gap}
"""


def test_compare_shows_a_changed_cell_a_replaced_picture_values_gaps_and_inputs(
    client: TestClient, draft: dict, alpha_reviewer: User, alpha_author: User, login
):
    red = _upload(client, draft, "red")
    v1 = save(
        client,
        red["version"],
        PLAN.format(weeks=2, picture=red["name"], seats=400, gap='{{< gap "ISO certificate" >}}'),
    )
    v1 = client.post(f"/versions/{v1['id']}/submit", json={"expected_head": v1["head_sha"]}).json()
    login(alpha_reviewer)
    client.post(f"/versions/{v1['id']}/decision", json={"decision": "return"})
    login(alpha_author)
    v2 = client.post(f"/versions/{v1['id']}/new-draft").json()
    blue = _upload(client, v2, "blue")
    v2 = save(
        client, blue["version"], PLAN.format(weeks=3, picture=blue["name"], seats=450, gap="")
    )
    v2 = client.put(
        f"/versions/{v2['id']}/inputs/price_per_seat",
        json={
            "value": "1,200",
            "unit": "PKR",
            "source_note": "Price list",
            "expected_head": v2["head_sha"],
        },
    ).json()

    body = client.get(f"/versions/{v1['id']}/compare/{v2['id']}").json()

    (plan,) = body["sections"]
    (table,) = plan["tables"]
    assert (table["id"], table["status"]) == ("tbl-plan", "changed")
    assert table["cells"] == [{"row": 1, "column": 2, "before": "2", "after": "3"}]
    assert plan["pictures"] == [{"before": red["name"], "after": blue["name"]}]
    assert {"kind": "number", "before": "400", "after": "450"} in plan["values"]
    assert plan["gaps_closed"] == ["ISO certificate"]
    assert body["inputs"] == [{"key": "price_per_seat", "before": None, "after": "1,200 PKR"}]
