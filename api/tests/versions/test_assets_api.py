"""Picture upload: one commit per new picture, content-hash names, checks on type and size."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.auth.models import User
from app.documents.images import MAX_BYTES

# Saving a section that shows the picture runs the format check.
pytestmark = pytest.mark.usefixtures("pandoc")


@pytest.fixture
def draft(client: TestClient, alpha_author: User, login) -> dict:
    login(alpha_author)
    response = client.post(
        "/documents", json={"title": "Response to Beta RFP", "document_type": "tender_response"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def png(colour: str = "red") -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (40, 20), colour).save(output, "PNG")
    return output.getvalue()


def upload(client: TestClient, version: dict, data: bytes, filename: str = "plan.png"):
    return client.post(
        f"/versions/{version['id']}/assets",
        files={"file": (filename, data, "image/png")},
        data={"expected_head": version["head_sha"]},
    )


def commit_messages(client: TestClient, version: dict) -> list[str]:
    return [c["message"] for c in client.get(f"/versions/{version['id']}/history").json()]


def test_upload_commits_the_picture_and_a_section_can_show_it(client: TestClient, draft: dict):
    response = upload(client, draft, png())

    assert response.status_code == 201, response.text
    body = response.json()
    name = body["name"]
    assert body["markdown"] == f"![](assets/{name})"
    assert f"assets/{name}" in body["version"]["assets"]
    assert commit_messages(client, draft)[0] == f"asset: {name}"

    version = body["version"]
    saved = client.put(
        f"/versions/{draft['id']}/sections/{version['sections'][0]['key']}",
        json={
            "content": f"## Introduction\n\n![Plan](assets/{name}){{#fig-plan}}",
            "expected_head": version["head_sha"],
        },
    )
    assert saved.status_code == 200, saved.text


def test_the_same_picture_twice_reuses_the_name(client: TestClient, draft: dict):
    first = upload(client, draft, png()).json()

    second = upload(client, first["version"], png(), filename="copy.png").json()

    assert second["name"] == first["name"]
    assert second["version"]["head_sha"] == first["version"]["head_sha"]
    assert len(commit_messages(client, draft)) == 2  # create + one asset


def test_a_different_picture_gets_a_different_name(client: TestClient, draft: dict):
    first = upload(client, draft, png("red")).json()

    second = upload(client, first["version"], png("blue")).json()

    assert second["name"] != first["name"]


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"%PDF-1.7 not a picture",
        b"\x89PNG" + bytes(MAX_BYTES),
    ],
)
def test_non_pictures_and_large_files_are_422(client: TestClient, draft: dict, data: bytes):
    response = upload(client, draft, data)

    assert response.status_code == 422
    assert len(commit_messages(client, draft)) == 1


def test_upload_with_a_stale_head_is_409(client: TestClient, draft: dict):
    first = upload(client, draft, png("red")).json()
    assert first["version"]["head_sha"] != draft["head_sha"]

    response = upload(client, draft, png("blue"))  # the old head

    assert response.status_code == 409


def test_only_the_draft_author_can_upload(
    client: TestClient, draft: dict, alpha_reviewer: User, login
):
    login(alpha_reviewer)

    assert upload(client, draft, png()).status_code == 403


def test_a_submitted_version_takes_no_uploads(client: TestClient, draft: dict):
    response = client.post(
        f"/versions/{draft['id']}/submit", json={"expected_head": draft["head_sha"]}
    )
    assert response.status_code == 200, response.text

    assert upload(client, draft, png()).status_code == 409


def test_another_org_cannot_upload(client: TestClient, draft: dict, beta_author: User, login):
    login(beta_author)

    assert upload(client, draft, png()).status_code == 404


def test_upload_needs_a_login(client: TestClient, draft: dict):
    client.post("/auth/logout")

    assert upload(client, draft, png()).status_code == 401


def test_a_stored_picture_can_be_read_back(client: TestClient, draft: dict):
    uploaded = upload(client, draft, png()).json()

    response = client.get(f"/versions/{draft['id']}/assets/{uploaded['name']}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert Image.open(io.BytesIO(response.content)).size == (40, 20)


@pytest.mark.parametrize(
    "name", ["img-0000000000000000.png", "document.qmd", "..%2Fdocument.qmd", "img-x.svg"]
)
def test_unknown_or_non_picture_names_are_404(client: TestClient, draft: dict, name: str):
    assert client.get(f"/versions/{draft['id']}/assets/{name}").status_code == 404


def test_another_org_cannot_read_a_picture(
    client: TestClient, draft: dict, beta_author: User, login
):
    name = upload(client, draft, png()).json()["name"]
    login(beta_author)

    assert client.get(f"/versions/{draft['id']}/assets/{name}").status_code == 404
