"""POST /meetings/import queues a meeting_import Job; the worker fetches and saves the meeting."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.counterparts.models import Counterpart
from app.jobs import service as jobs
from app.jobs.models import Job
from app.meetings import jobs as meeting_jobs
from app.meetings.errors import FirefliesError
from app.meetings.fireflies import FakeFirefliesClient, FirefliesTranscript
from app.meetings.models import Meeting

ONBOARDING = "ff-alpha-beta-onboarding"
HANDLERS = {meeting_jobs.JOB_KIND: meeting_jobs.run_import_job}


class StubClient:
    """Answers get_transcript with a given transcript or error."""

    def __init__(self, answer: FirefliesTranscript | FirefliesError):
        self.answer = answer

    def get_transcript(self, fireflies_id: str) -> FirefliesTranscript:
        if isinstance(self.answer, FirefliesError):
            raise self.answer
        return self.answer


@pytest.fixture
def use_client(monkeypatch: pytest.MonkeyPatch):
    """Make the Job handler use this client instead of the configured one."""

    def use(client) -> None:
        monkeypatch.setattr(meeting_jobs, "get_fireflies_client", lambda: client)

    return use


def _counterpart(db: Session, org: Organization, name: str = "Beta Manufacturing") -> Counterpart:
    counterpart = Counterpart(org_id=org.id, name=name)
    db.add(counterpart)
    db.flush()
    return counterpart


def _request_import(client: TestClient, counterpart: Counterpart, fireflies_id: str = ONBOARDING):
    body = {"fireflies_id": fireflies_id, "counterpart_id": str(counterpart.id)}
    return client.post("/meetings/import", json=body)


def _job(db: Session, job_id: str) -> Job:
    job = db.get(Job, uuid.UUID(job_id))
    db.refresh(job)
    return job


def test_import_queues_a_job(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)

    response = _request_import(client, counterpart)

    assert response.status_code == 202, response.text
    assert (response.json()["kind"], response.json()["state"]) == ("meeting_import", "queued")
    job = _job(db, response.json()["id"])
    # Ids only in the payload (rule 8).
    assert job.payload == {"fireflies_id": ONBOARDING, "counterpart_id": str(counterpart.id)}


def test_import_job_saves_meeting(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)
    job_id = _request_import(client, counterpart).json()["id"]

    jobs.run_one(db, HANDLERS)

    job = _job(db, job_id)
    assert job.state == "succeeded"
    meeting = db.get(Meeting, uuid.UUID(job.result["meeting_id"]))
    assert (meeting.org_id, meeting.counterpart_id, meeting.external_id) == (
        alpha.id,
        counterpart.id,
        ONBOARDING,
    )
    polled = client.get(f"/jobs/{job_id}").json()
    assert polled["state"] == "succeeded"


def test_already_imported_returns_finished_job(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)
    first_id = _request_import(client, counterpart).json()["id"]
    jobs.run_one(db, HANDLERS)
    meeting_id = _job(db, first_id).result["meeting_id"]

    again = _request_import(client, counterpart)

    assert again.status_code == 202
    assert again.json()["state"] == "succeeded"
    assert again.json()["result"] == {"meeting_id": meeting_id, "already_imported": True}
    assert jobs.run_one(db, HANDLERS) is None  # nothing new was queued
    count = db.scalars(select(Meeting.id).where(Meeting.org_id == alpha.id)).all()
    assert len(count) == 1


def test_fireflies_outage_is_retried(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login, use_client
) -> None:
    use_client(StubClient(FirefliesError("fireflies_unavailable", retry=True)))
    login(alpha_author)
    job_id = _request_import(client, _counterpart(db, alpha)).json()["id"]

    jobs.run_one(db, HANDLERS)

    job = _job(db, job_id)
    assert (job.state, job.attempts, job.error_code) == ("queued", 1, "fireflies_unavailable")


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        ("not_english", "not_english"),
        (FirefliesError("fireflies_not_configured", retry=False), "fireflies_not_configured"),
        (FirefliesError("fireflies_not_found", retry=False), "fireflies_not_found"),
    ],
    ids=["not_english", "missing_key", "not_found"],
)
def test_unfixable_failures_fail_without_retry(
    client: TestClient,
    db: Session,
    alpha: Organization,
    alpha_author: User,
    login,
    use_client,
    answer,
    code: str,
) -> None:
    if answer == "not_english":
        fetched = FakeFirefliesClient().get_transcript(ONBOARDING)
        spanish = "Gracias por venir. Queremos acordar el plan de incorporación para Beta hoy."
        segments = [s.model_copy(update={"text": spanish}) for s in fetched.transcript.segments]
        answer = FirefliesTranscript(
            transcript=fetched.transcript.model_copy(update={"segments": segments}),
            notes=fetched.notes,
        )
    use_client(StubClient(answer))
    login(alpha_author)
    job_id = _request_import(client, _counterpart(db, alpha)).json()["id"]

    jobs.run_one(db, HANDLERS)

    job = _job(db, job_id)
    assert (job.state, job.attempts, job.error_code) == ("failed", 1, code)
    assert db.scalars(select(Meeting.id).where(Meeting.org_id == alpha.id)).all() == []


def test_import_cross_org(
    client: TestClient, db: Session, alpha_author: User, beta: Organization, login
) -> None:
    beta_counterpart = _counterpart(db, beta, "Alpha Systems")
    login(alpha_author)

    response = _request_import(client, beta_counterpart)

    assert response.status_code == 404
    assert jobs.run_one(db, HANDLERS) is None  # no Job was queued


def test_import_needs_login(client: TestClient, db: Session, alpha: Organization) -> None:
    assert _request_import(client, _counterpart(db, alpha)).status_code == 401


def test_import_job_is_registered_with_the_worker() -> None:
    from app.jobs.worker import HANDLERS as WORKER_HANDLERS

    assert WORKER_HANDLERS[meeting_jobs.JOB_KIND] is meeting_jobs.run_import_job
