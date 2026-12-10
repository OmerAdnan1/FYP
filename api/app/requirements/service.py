"""Organization-scoped RFP uploads and extraction jobs."""

from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.config import get_settings
from app.documents.models import Document
from app.errors import NotFound
from app.jobs import service as jobs
from app.jobs.models import Job
from app.llm import LlmNotConfigured, get_llm
from app.requirements.models import RequirementRow, RequirementSet, RfpFile
from quorum_engine.llm import ModelRefused, ModelTimeout, ModelUnavailable
from quorum_engine.requirements.document import RfpUnreadable
from quorum_engine.requirements.extract import PROMPT_VERSION
from quorum_engine.requirements.pipeline import extract_requirements

JOB_KIND = "extract_requirements"


def _document(db: Session, user: SessionUser, doc_id: UUID, *, lock: bool = False) -> Document:
    query = select(Document).where(Document.id == doc_id, Document.org_id == user.org_id)
    doc = db.scalar(query.with_for_update() if lock else query)
    if doc is None:
        raise NotFound("Document not found.")
    return doc


def upload(db: Session, user: SessionUser, doc_id: UUID, data: bytes):
    _document(db, user, doc_id, lock=True)
    digest = sha256(data).hexdigest()
    settings = get_settings()
    model = "fake" if settings.use_fakes and not settings.use_real_model else settings.llm_model
    file = db.scalar(
        select(RfpFile).where(
            RfpFile.org_id == user.org_id, RfpFile.document_id == doc_id, RfpFile.sha256 == digest
        )
    )
    if file is None:
        folder = settings.rfp_dir / user.org_id.hex
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (digest + ".pdf")
        with NamedTemporaryFile(dir=folder, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(data)
        try:
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        file = RfpFile(
            org_id=user.org_id,
            document_id=doc_id,
            sha256=digest,
            stored_path=str(path),
            size=len(data),
            uploaded_by=user.id,
        )
        db.add(file)
        db.flush()
    current = db.scalar(
        select(RequirementSet)
        .where(RequirementSet.org_id == user.org_id, RequirementSet.document_id == doc_id)
        .order_by(RequirementSet.created_at.desc())
        .limit(1)
    )
    if (
        current
        and current.rfp_file_id == file.id
        and current.model == model
        and current.prompt_version == PROMPT_VERSION
    ):
        existing = jobs.get_job(db, user, current.job_id)
        if existing.state != "failed":
            return existing
    ident = uuid4()
    job = jobs.enqueue(db, user, JOB_KIND, {"set_id": str(ident)})
    db.add(
        RequirementSet(
            id=ident,
            org_id=user.org_id,
            document_id=doc_id,
            rfp_file_id=file.id,
            job_id=job.id,
            model=model,
            prompt_version=PROMPT_VERSION,
            status="extracting",
        )
    )
    db.commit()
    return jobs.to_out(job)


def run_extract(db: Session, job: Job, user: SessionUser) -> dict:
    item = db.scalar(
        select(RequirementSet)
        .where(RequirementSet.org_id == user.org_id, RequirementSet.job_id == job.id)
        .with_for_update()
    )
    if item is None:
        raise jobs.JobError("set_missing", retry=False)
    result = {"set_id": str(item.id)}
    if item.status == "ready":
        return result
    file = db.scalar(
        select(RfpFile).where(RfpFile.org_id == user.org_id, RfpFile.id == item.rfp_file_id)
    )
    if file is None:
        raise jobs.JobError("rfp_missing", retry=False)
    try:
        extracted = extract_requirements(
            Path(file.stored_path).read_bytes(), get_llm(), model=item.model
        )
    except RfpUnreadable as error:
        raise jobs.JobError(error.code, retry=False) from None
    except ModelTimeout:
        raise jobs.JobError("model_timeout") from None
    except ModelRefused:
        raise jobs.JobError("model_refused", retry=False) from None
    except (LlmNotConfigured, ModelUnavailable):
        raise jobs.JobError("model_unavailable") from None
    for position, req in enumerate(extracted.requirements):
        db.add(
            RequirementRow(
                org_id=user.org_id,
                set_id=item.id,
                position=position,
                status="active",
                data=req.model_dump(mode="json"),
            )
        )
    item.notes = extracted.notes.model_dump()
    item.status = "ready"
    return result


def get_requirements(db: Session, user: SessionUser, doc_id: UUID) -> dict:
    _document(db, user, doc_id)
    item = db.scalar(
        select(RequirementSet)
        .where(RequirementSet.org_id == user.org_id, RequirementSet.document_id == doc_id)
        .order_by(RequirementSet.created_at.desc())
        .limit(1)
    )
    if item is None:
        raise NotFound("RFP not found.")
    rows = db.scalars(
        select(RequirementRow)
        .where(RequirementRow.org_id == user.org_id, RequirementRow.set_id == item.id)
        .order_by(RequirementRow.position)
    ).all()
    job = jobs.get_job(db, user, item.job_id)
    return {
        "set": {
            "id": item.id,
            "status": "failed" if job.state == "failed" else item.status,
            "head": rows[-1].id if rows else item.id,
        },
        "requirements": [row.data for row in rows],
        "groups": [],
        "excerpts": [],
        "notes": item.notes,
    }
