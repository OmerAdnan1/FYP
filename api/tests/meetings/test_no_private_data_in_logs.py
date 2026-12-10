"""Rule 8: logs and Job records carry ids, codes, states and times only.

These tests run the real flows with every logger captured at DEBUG (the HTTP library too) and
fail if any transcript words, title, names, emails, Fireflies notes or the API key show up.
"""

import logging
import uuid

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.config import REPO_ROOT
from app.counterparts.models import Counterpart
from app.jobs import service as jobs
from app.jobs.models import Job
from app.meetings import jobs as meeting_jobs
from app.meetings.errors import FirefliesError
from app.meetings.fireflies import FakeFirefliesClient, FirefliesClient, FirefliesTranscript

ONBOARDING = "ff-alpha-beta-onboarding"
HANDLERS = {meeting_jobs.JOB_KIND: meeting_jobs.run_import_job}
VTT_FILE = REPO_ROOT / "seed" / "meetings" / "upload" / "alpha-beta-onboarding.vtt"
FAKE_KEY = "test-key-not-real"  # obviously fake, so the secret scanner lets it pass
SPANISH = "Gracias por venir. Queremos acordar el plan de incorporación para Beta hoy."


def _private_strings(fetched: FirefliesTranscript) -> list[str]:
    """Everything in a meeting that must never reach a log or a Job record."""
    transcript = fetched.transcript
    private = [transcript.title, *(s.text for s in transcript.segments)]
    for person in transcript.participants:
        private += [person.name, person.email or ""]
    private += [fetched.notes.overview or "", *fetched.notes.action_items]
    return [text for text in private if text]


ONBOARDING_PRIVATE = _private_strings(FakeFirefliesClient().get_transcript(ONBOARDING))


@pytest.fixture
def all_logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.DEBUG)
    return caplog


class StubClient:
    def __init__(self, answer: FirefliesTranscript | FirefliesError):
        self.answer = answer

    def get_transcript(self, fireflies_id: str) -> FirefliesTranscript:
        if isinstance(self.answer, FirefliesError):
            raise self.answer
        return self.answer


def _counterpart(db: Session, org: Organization) -> Counterpart:
    counterpart = Counterpart(org_id=org.id, name="Beta Manufacturing")
    db.add(counterpart)
    db.flush()
    return counterpart


def _run_import(client: TestClient, db: Session, counterpart: Counterpart) -> Job:
    body = {"fireflies_id": ONBOARDING, "counterpart_id": str(counterpart.id)}
    job_id = client.post("/meetings/import", json=body).json()["id"]
    jobs.run_one(db, HANDLERS)
    job = db.get(Job, uuid.UUID(job_id))
    db.refresh(job)
    return job


def _job_record(job: Job) -> str:
    return f"{job.payload} {job.result} {job.error_code}"


def _leaks(text: str, private: list[str]) -> list[str]:
    return [secret for secret in private if secret in text]


def test_import_logs_and_result_contain_no_transcript_text(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login, all_logs
) -> None:
    login(alpha_author)

    job = _run_import(client, db, _counterpart(db, alpha))

    assert job.state == "succeeded"
    assert set(job.result) == {"meeting_id", "already_imported"}
    assert all_logs.records, "nothing was logged, so this test would prove nothing"
    assert _leaks(all_logs.text, ONBOARDING_PRIVATE) == []
    assert _leaks(_job_record(job), ONBOARDING_PRIVATE) == []


@pytest.mark.parametrize("failure", ["not_english", "fireflies_error"])
def test_failed_import_stores_only_a_code(
    client: TestClient,
    db: Session,
    alpha: Organization,
    alpha_author: User,
    login,
    monkeypatch: pytest.MonkeyPatch,
    all_logs,
    failure: str,
) -> None:
    fetched = FakeFirefliesClient().get_transcript(ONBOARDING)
    if failure == "not_english":
        segments = [s.model_copy(update={"text": SPANISH}) for s in fetched.transcript.segments]
        answer = FirefliesTranscript(
            transcript=fetched.transcript.model_copy(update={"segments": segments}),
            notes=fetched.notes,
        )
        private = [SPANISH, fetched.transcript.title]
    else:
        answer = FirefliesError("fireflies_error", retry=False)
        private = ONBOARDING_PRIVATE
    monkeypatch.setattr(meeting_jobs, "get_fireflies_client", lambda: StubClient(answer))
    login(alpha_author)

    job = _run_import(client, db, _counterpart(db, alpha))

    assert (job.state, job.error_code, job.result) == ("failed", failure, None)
    assert _leaks(all_logs.text, private) == []
    assert _leaks(_job_record(job), private) == []


def test_upload_logs_contain_no_transcript_text(
    client: TestClient, db: Session, alpha: Organization, alpha_author: User, login, all_logs
) -> None:
    counterpart = _counterpart(db, alpha)
    login(alpha_author)
    spanish_file = f"WEBVTT\n\n00:01.000 --> 00:09.000\nAna Ruiz: {SPANISH} {SPANISH}\n"
    form = {"counterpart_id": str(counterpart.id)}

    saved = client.post(
        "/meetings/upload", files={"file": ("call.vtt", VTT_FILE.read_bytes())}, data=form
    )
    refused = client.post(
        "/meetings/upload", files={"file": ("call.vtt", spanish_file.encode())}, data=form
    )

    assert (saved.status_code, refused.status_code) == (201, 422)
    spoken = [s for s in ONBOARDING_PRIVATE if s.endswith(".")]  # the spoken lines
    assert _leaks(all_logs.text, [*spoken, SPANISH, "Ana Ruiz"]) == []
    assert _leaks(refused.text, [SPANISH, "Ana Ruiz"]) == []


def _client(handler) -> FirefliesClient:
    return FirefliesClient(
        api_url="https://fireflies.test/graphql",
        api_key=SecretStr(FAKE_KEY),
        transport=httpx2.MockTransport(handler),
        retry_wait_seconds=0,
    )


def _status(code: int):
    return lambda request: httpx2.Response(code, json={"errors": [{"message": "no"}]})


def _network_down(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("connection refused", request=request)


@pytest.mark.parametrize(
    "handler", [_status(401), _status(500), _network_down], ids=["401", "500", "network"]
)
def test_fireflies_key_never_logged(handler, all_logs) -> None:
    with pytest.raises(FirefliesError) as error:
        _client(handler).get_transcript(ONBOARDING)

    assert FAKE_KEY not in all_logs.text
    assert FAKE_KEY not in f"{error.value} {error.value!r} {error.value.code}"
