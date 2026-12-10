"""GET /meetings/fireflies: the "Sync now" list of Fireflies meetings not yet imported."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.auth.session import load_session_user
from app.counterparts.models import Counterpart
from app.main import app
from app.meetings.fireflies import FakeFirefliesClient, FirefliesError
from app.meetings.routes import fireflies_client
from app.meetings.service import import_transcript
from quorum_contracts.meetings import MeetingSource

ONBOARDING = "ff-alpha-beta-onboarding"
PRICING = "ff-alpha-beta-pricing"


class FailingClient:
    def __init__(self, code: str, *, retry: bool):
        self.error = FirefliesError(code, retry=retry)

    def list_recent(self, limit: int):
        raise self.error


@pytest.fixture
def use_client(client: TestClient):
    """Answer Fireflies calls with the given client for this test."""

    def use(fake) -> None:
        app.dependency_overrides[fireflies_client] = lambda: fake

    use(FakeFirefliesClient())
    return use


def _import_from_fake(db: Session, user: User, org: Organization, fireflies_id: str) -> None:
    counterpart = Counterpart(org_id=org.id, name="Beta Manufacturing")
    db.add(counterpart)
    db.flush()
    fetched = FakeFirefliesClient().get_transcript(fireflies_id)
    import_transcript(
        db,
        load_session_user(db, user.id),
        counterpart_id=counterpart.id,
        source=MeetingSource.FIREFLIES,
        external_id=fireflies_id,
        transcript=fetched.transcript,
        reference_notes=fetched.notes,
    )


def test_lists_only_meetings_not_yet_imported(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login, use_client
) -> None:
    _import_from_fake(db, alpha_author, alpha, PRICING)
    login(alpha_author)

    response = client.get("/meetings/fireflies")

    assert response.status_code == 200, response.text
    assert [m["fireflies_id"] for m in response.json()] == [ONBOARDING]
    assert response.json()[0]["title"] == "Alpha and Beta onboarding call"


def test_another_orgs_import_does_not_hide_a_meeting(
    client: TestClient,
    db: Session,
    alpha_author: User,
    beta: Organization,
    beta_author: User,
    login,
    use_client,
) -> None:
    _import_from_fake(db, beta_author, beta, PRICING)
    login(alpha_author)

    listed = client.get("/meetings/fireflies").json()

    assert [m["fireflies_id"] for m in listed] == [PRICING, ONBOARDING]


def test_fireflies_failure_returns_502_with_reason(
    client: TestClient, alpha_author: User, login, use_client
) -> None:
    use_client(FailingClient("fireflies_unavailable", retry=True))
    login(alpha_author)

    response = client.get("/meetings/fireflies")

    assert response.status_code == 502
    assert response.json()["code"] == "fireflies_unavailable"
    assert "Sync now" in response.json()["detail"]


def test_missing_key_returns_503(client: TestClient, alpha_author: User, login, use_client) -> None:
    use_client(FailingClient("fireflies_not_configured", retry=False))
    login(alpha_author)

    response = client.get("/meetings/fireflies")

    assert response.status_code == 503
    assert response.json()["code"] == "fireflies_not_configured"


def test_fireflies_list_needs_login(client: TestClient, use_client) -> None:
    assert client.get("/meetings/fireflies").status_code == 401
