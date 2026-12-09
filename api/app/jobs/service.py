"""Queue, claim and run Jobs (report rule 7: at most 3 attempts).

A route queues a Job and returns at once; the worker (`python -m app.jobs.worker`) claims
due Jobs with `SELECT … FOR UPDATE SKIP LOCKED`, so two workers never take the same Job.
A handler must be safe to run again: a Job can be retried after a failure, or after its
worker died mid-way. Payloads, results and error codes hold ids and short codes only.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.auth.session import SessionUser, load_session_user
from app.errors import NotFound
from app.jobs.models import MAX_ATTEMPTS, Job
from app.jobs.schemas import JobOut

logger = logging.getLogger(__name__)

RETRY_DELAYS = (timedelta(seconds=30), timedelta(minutes=2))  # after attempts 1 and 2
STALE_AFTER = timedelta(minutes=15)  # a running Job this old has lost its worker

# A handler gets the Job and the user who queued it, and returns its result (ids only).
Handler = Callable[[Session, Job, SessionUser], dict]


class JobError(Exception):
    """A known failure. `code` is stored on the Job; `retry=False` gives up at once."""

    def __init__(self, code: str, *, retry: bool = True):
        super().__init__(code)
        self.code = code
        self.retry = retry


def enqueue(db: Session, user: SessionUser, kind: str, payload: dict) -> Job:
    """Add a Job for the user's organization. The caller commits."""
    job = Job(
        id=uuid.uuid4(),
        org_id=user.org_id,
        kind=kind,
        payload=payload,
        state="queued",
        attempts=0,
        created_by=user.id,
    )
    db.add(job)
    db.flush()
    return job


def done(db: Session, user: SessionUser, kind: str, payload: dict, result: dict) -> Job:
    """A Job that is finished as it is created (e.g. the answer was already cached)."""
    job = enqueue(db, user, kind, payload)
    _finish(job, "succeeded", result=result)
    db.flush()
    return job


def get_job(db: Session, user: SessionUser, job_id: uuid.UUID) -> JobOut:
    job = db.scalars(select(Job).where(Job.id == job_id, Job.org_id == user.org_id)).first()
    if job is None:
        raise NotFound("Job not found.")
    return to_out(job)


def to_out(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        kind=job.kind,
        state=job.state,
        attempts=job.attempts,
        error_code=job.error_code,
        result=job.result,
    )


def claim_next(db: Session, kinds: list[str]) -> Job | None:
    """Mark the oldest due Job of these kinds as running and return it, or None.

    A worker claims only the kinds it has handlers for, so it never takes a Job it cannot run.
    """
    while True:
        job = db.scalars(
            select(Job)
            .where(
                Job.kind.in_(kinds),
                or_(
                    and_(Job.state == "queued", Job.run_after <= func.now()),
                    and_(Job.state == "running", Job.locked_at < func.now() - STALE_AFTER),
                ),
            )
            .order_by(Job.run_after)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if job is None:
            return None
        if job.attempts >= MAX_ATTEMPTS:
            # Its worker died on the last attempt: give up rather than run it a fourth time.
            _finish(job, "failed", error_code="worker_lost")
            db.commit()
            continue
        job.state = "running"
        job.attempts += 1
        job.locked_at = func.now()
        db.commit()
        return job


def run_one(db: Session, handlers: dict[str, Handler]) -> Job | None:
    """Claim one Job and run it. Returns the Job, or None when nothing was due."""
    job = claim_next(db, sorted(handlers))
    if job is None:
        return None
    try:
        handler = handlers[job.kind]
        user = load_session_user(db, job.created_by)
        if user is None or user.org_id != job.org_id:
            raise JobError("user_gone", retry=False)
        result = handler(db, job, user)
    except JobError as error:
        db.rollback()
        _failed(job, error.code, retry=error.retry)
    except Exception as error:  # noqa: BLE001 - any failure is recorded, never lost
        db.rollback()
        # The type only: an exception message may quote document text (rule 8).
        logger.error("job %s (%s) raised %s", job.id, job.kind, type(error).__name__)
        _failed(job, "internal_error", retry=True)
    else:
        _finish(job, "succeeded", result=result)
    db.commit()
    logger.info("job %s (%s) %s after %d attempt(s)", job.id, job.kind, job.state, job.attempts)
    return job


def _failed(job: Job, code: str, *, retry: bool) -> None:
    if retry and job.attempts < MAX_ATTEMPTS:
        job.state = "queued"
        job.error_code = code
        job.locked_at = None
        job.run_after = func.now() + RETRY_DELAYS[job.attempts - 1]
    else:
        _finish(job, "failed", error_code=code)


def _finish(job: Job, state: str, *, result: dict | None = None, error_code: str | None = None):
    job.state = state
    job.result = result
    job.error_code = error_code
    job.locked_at = None
    job.finished_at = func.now()
