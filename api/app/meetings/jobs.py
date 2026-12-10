"""The meeting_import Job: fetch one Fireflies meeting and save it.

`request_import` runs in the request: it checks the counterpart and queues the Job (or returns a
finished one if the meeting was imported before). `run_import_job` runs in the worker. Payloads
and results hold ids only (AGENTS.md rule 8). Kept apart from service.py and fireflies.py,
which import each other's types, to avoid an import loop.
"""

import uuid

from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.counterparts.service import get_counterpart
from app.errors import NotFound
from app.jobs import service as jobs
from app.jobs.models import Job
from app.jobs.schemas import JobOut
from app.meetings.checks import TranscriptRefused
from app.meetings.errors import FirefliesError
from app.meetings.fireflies import get_fireflies_client
from app.meetings.service import find_meeting_id, import_transcript
from quorum_contracts.meetings import MeetingImportRequest, MeetingSource

JOB_KIND = "meeting_import"


def request_import(db: Session, user: SessionUser, body: MeetingImportRequest) -> JobOut:
    """Queue the import, or return a finished Job when this org already imported the meeting."""
    get_counterpart(db, user, body.counterpart_id)  # NotFound (404) for another org's
    payload = {"fireflies_id": body.fireflies_id, "counterpart_id": str(body.counterpart_id)}
    existing_id = find_meeting_id(db, user, MeetingSource.FIREFLIES, body.fireflies_id)
    if existing_id is not None:
        job = jobs.done(db, user, JOB_KIND, payload, _result(existing_id, already_imported=True))
    else:
        job = jobs.enqueue(db, user, JOB_KIND, payload)
    db.commit()
    return jobs.to_out(job)


def run_import_job(db: Session, job: Job, user: SessionUser) -> dict:
    """The worker's handler. Safe to run again: import_transcript never saves a meeting twice."""
    fireflies_id = job.payload["fireflies_id"]
    try:
        fetched = get_fireflies_client().get_transcript(fireflies_id)
        result = import_transcript(
            db,
            user,
            counterpart_id=uuid.UUID(job.payload["counterpart_id"]),
            source=MeetingSource.FIREFLIES,
            external_id=fireflies_id,
            transcript=fetched.transcript,
            reference_notes=fetched.notes,
        )
    except FirefliesError as error:
        # Only an outage is worth retrying; a missing key or meeting stays missing.
        raise jobs.JobError(error.code, retry=error.retry) from None
    except TranscriptRefused as error:
        raise jobs.JobError(error.code, retry=False) from None  # too_long, not_english
    except NotFound:
        raise jobs.JobError("counterpart_not_found", retry=False) from None
    return _result(result.meeting_id, already_imported=result.already_imported)


def _result(meeting_id: uuid.UUID, *, already_imported: bool) -> dict:
    return {"meeting_id": str(meeting_id), "already_imported": already_imported}
