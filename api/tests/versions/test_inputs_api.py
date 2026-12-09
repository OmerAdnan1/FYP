"""A person supplies a current value for an input (rule 4): PUT /versions/{id}/inputs/{key}."""

import pytest
from fastapi.testclient import TestClient

from app.auth.models import User

pytestmark = pytest.mark.usefixtures("pandoc")  # saves run the format check

PRICING = "## Pricing\n\nPrice per seat: {{< input price_per_seat >}}\n"
VALUE = {"value": "1,200", "unit": "PKR", "source_note": "Price list 2026 (synthetic)"}


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    """A draft whose first section uses the input `price_per_seat`."""
    login(alpha_author)
    created = client.post(
        "/documents", json={"title": "Bid", "document_type": "tender_response"}
    ).json()
    key = created["sections"][0]["key"]
    response = client.put(
        f"/versions/{created['id']}/sections/{key}",
        json={"content": PRICING, "expected_head": created["head_sha"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


def supply(client: TestClient, version: dict, key: str = "price_per_seat", **body):
    return client.put(
        f"/versions/{version['id']}/inputs/{key}",
        json={**VALUE, "expected_head": version["head_sha"], **body},
    )


def test_the_author_supplies_a_value_and_it_is_committed(
    client: TestClient, draft: dict, alpha_author: User
):
    response = supply(client, draft)

    assert response.status_code == 200, response.text
    entry = response.json()["inputs"]["price_per_seat"]
    assert (entry["value"], entry["unit"], entry["source_note"]) == (
        "1,200",
        "PKR",
        "Price list 2026 (synthetic)",
    )
    assert entry["supplied_by"] == str(alpha_author.id)
    assert entry["supplied_at"].endswith("Z")
    history = client.get(f"/versions/{draft['id']}/history").json()
    assert history[0]["message"] == "input: price_per_seat"


def test_a_second_value_replaces_the_first(client: TestClient, draft: dict):
    first = supply(client, draft).json()

    second = supply(client, first, value="1,350").json()

    assert second["inputs"]["price_per_seat"]["value"] == "1,350"


def test_a_stale_head_is_409(client: TestClient, draft: dict):
    supply(client, draft)

    assert supply(client, draft).status_code == 409


def test_an_input_no_section_uses_is_422(client: TestClient, draft: dict):
    assert supply(client, draft, key="setup_fee").status_code == 422


@pytest.mark.parametrize(
    "body",
    [{"value": ""}, {"value": "   "}, {"source_note": ""}, {"value": "x" * 201}],
)
def test_a_value_and_a_source_note_are_required(client: TestClient, draft: dict, body: dict):
    assert supply(client, draft, **body).status_code == 422


def test_a_bad_key_is_422(client: TestClient, draft: dict):
    assert supply(client, draft, key="Price-Per-Seat").status_code == 422


def test_only_the_drafts_author_may_supply(
    client: TestClient, draft: dict, alpha_reviewer: User, login
):
    login(alpha_reviewer)

    assert supply(client, draft).status_code == 403


def test_a_submitted_version_takes_no_inputs(client: TestClient, draft: dict):
    submitted = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
    ).json()

    assert supply(client, {**draft, "head_sha": submitted["commit_sha"]}).status_code == 409


def test_another_org_gets_404(client: TestClient, draft: dict, beta_author: User, login):
    login(beta_author)

    assert supply(client, draft).status_code == 404
