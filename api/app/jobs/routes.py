"""Poll a Job: GET /jobs/{id}."""

import uuid

from fastapi import APIRouter

from app.auth.session import CurrentUser
from app.db import DbSession
from app.jobs import service
from app.jobs.schemas import JobOut

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession) -> JobOut:
    return service.get_job(db, user, job_id)
