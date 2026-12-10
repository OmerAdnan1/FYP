"""GET /meetings and GET /meetings/{id}: an organization sees its own meetings, and only those."""

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.auth.session import load_session_user
from app.config import REPO_ROOT
from app.counterparts.models import Counterpart
from app.meetings.fireflies import FakeFirefliesClient
from app.meetings.service import import_transcript
from app.meetings.upload import upload_transcript
from quorum_contracts.meetings import MeetingSource

ONBOARDING = "ff-alpha-beta-onboarding"  # held 2026-12-01 (see seed/meetings/fireflies)
PRICING = "ff-alpha-beta-pricing"  # held a week later
SRT_FILE = REPO_ROOT / "seed" / "meetings" / "upload" / "alpha-beta-onboarding.srt"


def _counterpart(db: Session, org: Organization, name: str = "Beta Manufacturing") -> Counterpart:
    counterpart = Counterpart(org_id=org.id, name=name)
    db.add(counterpart)
    db.flush()
    return counterpart


def _from_fireflies(db: Session, user: User, counterpart: Counterpart, fireflies_id: str):
    fetched = FakeFirefliesClient().get_transcript(fireflies_id)
    return import_transcript(
        db,
        load_session_user(db, user.id),
        counterpart_id=counterpart.id,
        source=MeetingSource.FIREFLIES,
        external_id=fireflies_id,
        transcript=fetched.transcript,
        reference_notes=fetched.notes,
    ).meeting_id


def test_list_shows_counterpart_and_state(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    meeting_id = _from_fireflies(db, alpha_author, counterpart, ONBOARDING)
    login(alpha_author)

    response = client.get("/meetings")

    assert response.status_code == 200
    [row] = response.json()
    assert row["id"] == str(meeting_id)
    assert row["title"] == "Alpha and Beta onboarding call"
    assert row["counterpart"] == {"id": str(counterpart.id), "name": "Beta Manufacturing"}
    assert (row["source"], row["state"]) == ("fireflies", "imported")


def test_list_is_newest_first(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    older = _from_fireflies(db, alpha_author, counterpart, ONBOARDING)
    newer = _from_fireflies(db, alpha_author, counterpart, PRICING)
    login(alpha_author)

    ids = [row["id"] for row in client.get("/meetings").json()]

    assert ids == [str(newer), str(older)]


def test_list_is_empty_without_meetings(client: TestClient, alpha_author: User, login) -> None:
    login(alpha_author)

    assert client.get("/meetings").json() == []


def test_get_meeting_returns_segments_in_order_and_notes(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    meeting_id = _from_fireflies(db, alpha_author, counterpart, ONBOARDING)
    expected = FakeFirefliesClient().get_transcript(ONBOARDING)
    login(alpha_author)

    response = client.get(f"/meetings/{meeting_id}")

    assert response.status_code == 200
    meeting = response.json()
    assert meeting["counterpart"]["name"] == "Beta Manufacturing"
    assert meeting["transcript_version_no"] == 1
    assert meeting["segments"] == [s.model_dump() for s in expected.transcript.segments]
    assert sorted(p["name"] for p in meeting["participants"]) == [
        "Bilal Ahmed",
        "Nadia Malik",
        "Sara Khan",
    ]
    assert meeting["reference_overview"] == expected.notes.overview
    assert meeting["reference_action_items"] == expected.notes.action_items


def test_upload_meeting_has_no_reference_notes(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    result = upload_transcript(
        db,
        load_session_user(db, alpha_author.id),
        counterpart_id=counterpart.id,
        filename="onboarding.srt",
        data=SRT_FILE.read_bytes(),
        held_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
    )
    login(alpha_author)

    meeting = client.get(f"/meetings/{result.meeting_id}").json()

    assert meeting["source"] == "upload"
    assert len(meeting["segments"]) == 7
    assert (meeting["reference_overview"], meeting["reference_action_items"]) == (None, [])


def test_get_meeting_cross_org_returns_404(
    client: TestClient,
    db: Session,
    alpha: Organization,
    alpha_author: User,
    beta_author: User,
    login,
) -> None:
    alphas_meeting = _from_fireflies(db, alpha_author, _counterpart(db, alpha), ONBOARDING)
    login(beta_author)

    response = client.get(f"/meetings/{alphas_meeting}")

    assert response.status_code == 404
    assert "Beta" not in response.text  # nothing of Alpha's meeting leaks in the error


def test_beta_cannot_see_alpha_meeting(
    client: TestClient,
    db: Session,
    alpha: Organization,
    beta: Organization,
    alpha_author: User,
    beta_author: User,
    login,
) -> None:
    _from_fireflies(db, alpha_author, _counterpart(db, alpha), ONBOARDING)
    betas_meeting = _from_fireflies(
        db, beta_author, _counterpart(db, beta, "Alpha Systems"), PRICING
    )
    login(beta_author)

    ids = [row["id"] for row in client.get("/meetings").json()]

    assert ids == [str(betas_meeting)]


def test_unknown_meeting_returns_404(client: TestClient, alpha_author: User, login) -> None:
    login(alpha_author)

    assert client.get(f"/meetings/{uuid.uuid4()}").status_code == 404


def test_meetings_need_login(client: TestClient) -> None:
    assert client.get("/meetings").status_code == 401
    assert client.get(f"/meetings/{uuid.uuid4()}").status_code == 401
