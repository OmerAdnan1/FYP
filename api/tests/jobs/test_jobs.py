"""Jobs: claim, run, retry, give up after 3 attempts, and poll from the API."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.auth.session import SessionUser, load_session_user
from app.jobs import service
from app.jobs.models import Job
from app.jobs.service import STALE_AFTER, JobError


@pytest.fixture
def author(db: Session, alpha_author: User) -> SessionUser:
    return load_session_user(db, alpha_author.id)


def queue(db: Session, user: SessionUser, kind: str = "test_echo") -> Job:
    job = service.enqueue(db, user, kind, {"value": 42})
    db.commit()
    return job


def make_due(db: Session, job: Job) -> None:
    """Skip the retry wait, as if its time had come."""
    job.run_after = func.now()
    db.commit()


def echo(db: Session, job: Job, user: SessionUser) -> dict:
    return {"value": job.payload["value"], "user": str(user.id)}


def boom(db: Session, job: Job, user: SessionUser) -> dict:
    raise RuntimeError("secret document text")


def test_a_queued_job_is_claimed_once(db: Session, author: SessionUser):
    job = queue(db, author)

    claimed = service.claim_next(db, ["test_echo"])

    assert claimed.id == job.id
    assert (claimed.state, claimed.attempts) == ("running", 1)
    assert service.claim_next(db, ["test_echo"]) is None


def test_a_worker_never_claims_kinds_it_cannot_run(db: Session, author: SessionUser):
    queue(db, author, kind="test_other")

    assert service.claim_next(db, ["test_echo"]) is None


def test_a_successful_job_stores_its_result(db: Session, author: SessionUser):
    job = queue(db, author)

    service.run_one(db, {"test_echo": echo})

    db.refresh(job)
    assert job.state == "succeeded"
    assert job.result == {"value": 42, "user": str(author.id)}
    assert job.finished_at is not None


def test_a_failed_job_waits_and_is_retried(db: Session, author: SessionUser):
    job = queue(db, author)

    service.run_one(db, {"test_echo": boom})

    db.refresh(job)
    assert (job.state, job.attempts, job.error_code) == ("queued", 1, "internal_error")
    assert service.run_one(db, {"test_echo": boom}) is None  # not due yet


def test_a_job_gives_up_after_three_attempts(db: Session, author: SessionUser):
    job = queue(db, author)

    for _ in range(3):
        service.run_one(db, {"test_echo": boom})
        db.refresh(job)
        make_due(db, job)

    db.refresh(job)
    assert (job.state, job.attempts, job.error_code) == ("failed", 3, "internal_error")
    assert service.run_one(db, {"test_echo": boom}) is None


def test_a_permanent_error_fails_at_once(db: Session, author: SessionUser):
    job = queue(db, author)

    def not_found(db, job, user):
        raise JobError("version_not_found", retry=False)

    service.run_one(db, {"test_echo": not_found})

    db.refresh(job)
    assert (job.state, job.attempts, job.error_code) == ("failed", 1, "version_not_found")


def test_a_handler_failure_undoes_its_database_changes(
    db: Session, author: SessionUser, alpha: Organization
):
    queue(db, author)

    def half_done(db, job, user):
        db.get(Organization, alpha.id).name = "Changed"
        db.flush()
        raise RuntimeError("stopped")

    service.run_one(db, {"test_echo": half_done})

    db.refresh(alpha)
    assert alpha.name != "Changed"


def test_errors_are_logged_without_their_message(
    db: Session, author: SessionUser, caplog: pytest.LogCaptureFixture
):
    queue(db, author)

    with caplog.at_level(logging.INFO):
        service.run_one(db, {"test_echo": boom})

    assert "RuntimeError" in caplog.text
    assert "secret document text" not in caplog.text


def test_a_job_whose_worker_died_is_claimed_again(db: Session, author: SessionUser):
    job = queue(db, author)
    service.claim_next(db, ["test_echo"])
    job.locked_at = func.now() - STALE_AFTER * 2
    db.commit()

    service.run_one(db, {"test_echo": echo})

    db.refresh(job)
    assert (job.state, job.attempts) == ("succeeded", 2)


def test_a_dead_worker_on_the_last_attempt_fails_the_job(db: Session, author: SessionUser):
    job = queue(db, author)
    job.state, job.attempts, job.locked_at = "running", 3, func.now() - STALE_AFTER * 2
    db.commit()

    assert service.claim_next(db, ["test_echo"]) is None

    db.refresh(job)
    assert (job.state, job.error_code) == ("failed", "worker_lost")


def test_a_job_whose_user_is_gone_fails(db: Session, author: SessionUser, monkeypatch):
    job = queue(db, author)
    monkeypatch.setattr(service, "load_session_user", lambda db, user_id: None)

    service.run_one(db, {"test_echo": echo})

    db.refresh(job)
    assert (job.state, job.error_code) == ("failed", "user_gone")


def test_polling_a_job_shows_its_state(
    client: TestClient, db: Session, author: SessionUser, alpha_author: User, login
):
    job = queue(db, author)
    login(alpha_author)

    response = client.get(f"/jobs/{job.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(job.id),
        "kind": "test_echo",
        "state": "queued",
        "attempts": 0,
        "error_code": None,
        "result": None,
    }


def test_another_org_cannot_see_a_job(
    client: TestClient, db: Session, author: SessionUser, beta_author: User, login
):
    job = queue(db, author)
    login(beta_author)

    assert client.get(f"/jobs/{job.id}").status_code == 404


def test_polling_needs_a_login(client: TestClient, db: Session, author: SessionUser):
    job = queue(db, author)

    assert client.get(f"/jobs/{job.id}").status_code == 401
