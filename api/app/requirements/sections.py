"""Force a skipped RFP section back in (M6 plan step 4, ticket #36).

Triage skips only sections the model is sure are boilerplate, and lists them. An author
who disagrees names one; a Job extracts that section alone and adds its requirements to the
current set. The section's ledger rows are replaced, so the coverage counts stay true.
"""

from collections import Counter
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.errors import Conflict, NotFound
from app.jobs import service as jobs
from app.jobs.models import Job
from app.jobs.schemas import JobOut
from app.requirements import service
from app.requirements.models import (
    RequirementGroup,
    RequirementRow,
    RequirementSet,
    RfpBlock,
    RfpFile,
)
from quorum_contracts.requirements import Coverage, ExtractionNotes

JOB_KIND = "extract_section"


def request_include(db: Session, user: SessionUser, doc_id: UUID, section_id: str) -> JobOut:
    service.require_author(user)
    service.get_document(db, user, doc_id)
    item = service.latest_set(db, user, doc_id)
    if item is None or item.status != "ready":
        raise NotFound("No extracted RFP for this document.")
    notes = ExtractionNotes.model_validate(item.notes)
    if section_id not in {skipped.section_id for skipped in notes.skipped_sections}:
        raise Conflict("That section was not skipped.")

    payload = {"set_id": str(item.id), "section_id": section_id}
    pending = db.scalars(
        select(Job).where(
            Job.org_id == user.org_id,
            Job.kind == JOB_KIND,
            Job.state.in_(("queued", "running")),
            Job.payload["set_id"].astext == payload["set_id"],
            Job.payload["section_id"].astext == section_id,
        )
    ).first()
    job = pending or jobs.enqueue(db, user, JOB_KIND, payload)
    db.commit()
    return jobs.to_out(job)


def run_include(db: Session, job: Job, user: SessionUser) -> dict:
    """The worker's handler. Safe to run again: a section already forced in is left alone."""
    section_id = job.payload["section_id"]
    item = db.scalar(
        select(RequirementSet)
        .where(
            RequirementSet.org_id == user.org_id, RequirementSet.id == UUID(job.payload["set_id"])
        )
        .with_for_update()
    )
    if item is None:
        raise jobs.JobError("set_missing", retry=False)
    result = {"set_id": str(item.id), "section_id": section_id}
    notes = ExtractionNotes.model_validate(item.notes)
    if section_id not in {skipped.section_id for skipped in notes.skipped_sections}:
        return result  # done on an earlier attempt

    file = db.scalar(
        select(RfpFile).where(RfpFile.org_id == user.org_id, RfpFile.id == item.rfp_file_id)
    )
    if file is None:
        raise jobs.JobError("rfp_missing", retry=False)
    extracted = service.run_engine(file, item.model, only={section_id})

    content = [r for r in extracted.requirements if r.kind == "content"]
    if content:
        groups = service.group_list(db, user, item)
        other = next((g["id"] for g in groups if g["name"] == "Other"), None)
        if other is None:
            group = RequirementGroup(
                org_id=user.org_id, set_id=item.id, name="Other", order=len(groups)
            )
            db.add(group)
            db.flush()
            other = str(group.id)
        for requirement in content:
            requirement.group_id = other
    _add_rows(db, user, item, extracted.requirements)
    db.execute(
        delete(RfpBlock).where(
            RfpBlock.org_id == user.org_id,
            RfpBlock.set_id == item.id,
            RfpBlock.section == section_id,
        )
    )
    service.save_ledger(db, user, item, extracted.ledger)
    db.flush()

    notes.skipped_sections = [s for s in notes.skipped_sections if s.section_id != section_id]
    notes.rejected_quotes += extracted.notes.rejected_quotes
    notes.coverage = _coverage(db, user, item, ocr_pages=notes.coverage.ocr_pages)
    item.notes = {**item.notes, **notes.model_dump()}
    return result


def _add_rows(db: Session, user: SessionUser, item: RequirementSet, requirements: list) -> None:
    last = db.scalar(
        select(func.max(RequirementRow.position)).where(
            RequirementRow.org_id == user.org_id, RequirementRow.set_id == item.id
        )
    )
    start = -1 if last is None else last
    for offset, requirement in enumerate(requirements, start=1):
        db.add(
            RequirementRow(
                org_id=user.org_id,
                set_id=item.id,
                position=start + offset,
                status="active",
                data=requirement.model_dump(mode="json"),
            )
        )


def _coverage(db: Session, user: SessionUser, item: RequirementSet, *, ocr_pages: int) -> Coverage:
    """Counts per disposition, recomputed from the ledger rows."""
    dispositions = db.scalars(
        select(RfpBlock.disposition).where(
            RfpBlock.org_id == user.org_id, RfpBlock.set_id == item.id
        )
    ).all()
    return Coverage(**Counter(dispositions), ocr_pages=ocr_pages)
