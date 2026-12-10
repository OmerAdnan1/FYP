"""POST /meetings/upload: a caption file plus a counterpart becomes a meeting, in the request."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.auth.session import load_session_user
from app.config import REPO_ROOT
from app.counterparts.models import Counterpart
from app.meetings import upload
from app.meetings.fireflies import FakeFirefliesClient
from app.meetings.models import Meeting, TranscriptSegment, TranscriptVersion
from app.meetings.service import import_transcript
from quorum_contracts.meetings import MeetingSource

VTT_FILE = REPO_ROOT / "seed" / "meetings" / "upload" / "alpha-beta-onboarding.vtt"
SRT_FILE = VTT_FILE.with_suffix(".srt")


def _counterpart(db: Session, org: Organization) -> Counterpart:
    counterpart = Counterpart(org_id=org.id, name="Beta Manufacturing")
    db.add(counterpart)
    db.flush()
    return counterpart


def _upload(client: TestClient, data: bytes, form: dict, name: str = "Onboarding call.vtt"):
    return client.post("/meetings/upload", files={"file": (name, data, "text/vtt")}, data=form)


def _meeting_count(db: Session, org: Organization) -> int:
    return db.scalar(select(func.count()).select_from(Meeting).where(Meeting.org_id == org.id))


def test_upload_saves_the_meeting(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)

    response = _upload(
        client,
        VTT_FILE.read_bytes(),
        {"counterpart_id": str(counterpart.id), "held_at": "2026-12-01T10:00:00Z"},
    )

    assert response.status_code == 201
    assert response.json()["already_imported"] is False
    meeting = db.get(Meeting, uuid.UUID(response.json()["meeting_id"]))
    assert (meeting.org_id, meeting.counterpart_id) == (alpha.id, counterpart.id)
    assert (meeting.source, meeting.title) == ("upload", "Onboarding call")
    assert meeting.held_at.isoformat() == "2026-12-01T10:00:00+00:00"
    segments = db.scalar(
        select(func.count())
        .select_from(TranscriptSegment)
        .join(TranscriptVersion)
        .where(TranscriptVersion.meeting_id == meeting.id)
    )
    assert segments == 7


def test_upload_requires_counterpart(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    login(alpha_author)

    response = _upload(client, VTT_FILE.read_bytes(), {})

    assert response.status_code == 422
    assert _meeting_count(db, alpha) == 0


def test_upload_over_limit_refused(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)
    too_much_speech = "Ali: " + "we agree " * 25_000  # over 200,000 characters, under 1 MB
    data = f"1\n00:00:01,000 --> 00:00:02,000\n{too_much_speech}\n".encode()

    response = _upload(client, data, {"counterpart_id": str(counterpart.id)})

    assert response.status_code == 422
    assert response.json()["code"] == "too_long"
    assert _meeting_count(db, alpha) == 0


def test_upload_larger_than_the_file_limit_refused(
    client: TestClient,
    db: Session,
    alpha: Organization,
    alpha_author: User,
    login,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(upload, "MAX_UPLOAD_BYTES", 100)
    counterpart = _counterpart(db, alpha)
    login(alpha_author)

    response = _upload(client, VTT_FILE.read_bytes(), {"counterpart_id": str(counterpart.id)})

    assert response.status_code == 422
    assert response.json()["code"] == "upload_too_large"


def test_unreadable_file_refused_with_its_reason(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)

    response = _upload(client, b"Minutes of the call", {"counterpart_id": str(counterpart.id)})

    assert response.status_code == 422
    assert response.json()["code"] == "upload_not_captions"
    assert "Caption 1" in response.json()["detail"]


def test_duplicate_upload_skipped(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)
    form = {"counterpart_id": str(counterpart.id)}
    first = _upload(client, VTT_FILE.read_bytes(), form)

    again = _upload(client, VTT_FILE.read_bytes(), form, name="renamed.vtt")

    assert again.status_code == 200
    assert again.json() == {"meeting_id": first.json()["meeting_id"], "already_imported": True}
    assert _meeting_count(db, alpha) == 1


def test_upload_cross_org(
    client: TestClient,
    db: Session,
    alpha: Organization,
    beta: Organization,
    beta_author: User,
    login,
) -> None:
    alphas_counterpart = _counterpart(db, alpha)
    login(beta_author)

    response = _upload(
        client, VTT_FILE.read_bytes(), {"counterpart_id": str(alphas_counterpart.id)}
    )

    assert response.status_code == 404
    assert _meeting_count(db, alpha) == 0
    assert _meeting_count(db, beta) == 0


def test_same_file_in_two_orgs_gives_each_its_own_meeting(
    client: TestClient,
    db: Session,
    alpha: Organization,
    beta: Organization,
    alpha_author: User,
    beta_author: User,
    login,
) -> None:
    login(alpha_author)
    _upload(client, VTT_FILE.read_bytes(), {"counterpart_id": str(_counterpart(db, alpha).id)})
    login(beta_author)

    response = _upload(
        client, VTT_FILE.read_bytes(), {"counterpart_id": str(_counterpart(db, beta).id)}
    )

    assert response.status_code == 201
    assert (_meeting_count(db, alpha), _meeting_count(db, beta)) == (1, 1)


def test_upload_needs_login(client: TestClient) -> None:
    response = _upload(client, VTT_FILE.read_bytes(), {"counterpart_id": str(uuid.uuid4())})

    assert response.status_code == 401


def test_upload_of_a_meeting_already_imported_from_fireflies_is_skipped(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    fetched = FakeFirefliesClient().get_transcript("ff-alpha-beta-onboarding")
    from_fireflies = import_transcript(
        db,
        load_session_user(db, alpha_author.id),
        counterpart_id=counterpart.id,
        source=MeetingSource.FIREFLIES,
        external_id="ff-alpha-beta-onboarding",
        transcript=fetched.transcript,
        reference_notes=fetched.notes,
    )
    login(alpha_author)

    response = _upload(client, SRT_FILE.read_bytes(), {"counterpart_id": str(counterpart.id)})

    assert response.status_code == 200
    assert response.json() == {
        "meeting_id": str(from_fireflies.meeting_id),
        "already_imported": True,
    }
    assert _meeting_count(db, alpha) == 1
