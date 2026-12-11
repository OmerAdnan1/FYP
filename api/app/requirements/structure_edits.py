"""Save an author's response outline as a new revision of the same extraction."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.errors import Conflict, Forbidden, NotFound
from app.requirements import service
from app.requirements.models import StructureRevision
from app.versions.models import DocumentVersion
from quorum_contracts.requirements import ResponseSection, SubmissionRule

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class SectionEdit(BaseModel):
    id: Text
    title: Text
    parent_id: str | None = None
    kind: Literal["section", "form", "annex", "artifact"]
    group_ids: list[str] = []


class RuleEdit(BaseModel):
    id: Text
    topic: Literal[
        "format",
        "font",
        "page_limit",
        "file",
        "copies",
        "language",
        "delivery",
        "signature",
        "other",
    ]
    text: Text


class Edit(BaseModel):
    expected_head: UUID
    sections: list[SectionEdit]
    rules: list[RuleEdit]


def edited_snapshot(current: dict, change: Edit, groups: set[str]) -> dict:
    old_sections = {s["id"]: s for s in current["sections"]}
    seen = set()
    sections = []
    for order, part in enumerate(change.sections, 1):
        if part.id in seen or (part.parent_id is not None and part.parent_id not in seen):
            raise HTTPException(422, "Each section needs a unique ID and must follow its parent.")
        seen.add(part.id)
        for gid in part.group_ids:
            if gid not in groups:
                raise HTTPException(
                    422, "Each group must belong to this extraction and appear at most once."
                )
            groups.remove(gid)
        fields = part.model_dump()
        old = old_sections.get(part.id)
        values = dict(old or {"basis": "proposed", "origin": "added"})
        if old and (old["order"] != order or any(old[k] != v for k, v in fields.items())):
            values["origin"] = "edited"
            if old["title"] != part.title:
                values.update(source=None, basis="proposed", heading_locked=False)
        values.update(fields, order=order)
        sections.append(ResponseSection.model_validate(values).model_dump())
    rules = []
    old_rules = {r["id"]: r for r in current["rules"]}
    seen.clear()
    for rule in change.rules:
        if rule.id in seen:
            raise HTTPException(422, "Each rule needs a unique ID.")
        seen.add(rule.id)
        old = old_rules.get(rule.id)
        if old and old["text"] == rule.text and old["topic"] == rule.topic:
            rules.append(old)
        else:
            rules.append(
                SubmissionRule(
                    **rule.model_dump(), origin="edited" if old else "added", source=None
                ).model_dump()
            )
    return {"sections": sections, "rules": rules}


def save(db: Session, user: SessionUser, doc_id: UUID, change: Edit):
    service.get_document(db, user, doc_id, lock=True)
    service.require_author(user)
    draft = db.scalar(
        select(DocumentVersion)
        .where(
            DocumentVersion.org_id == user.org_id,
            DocumentVersion.document_id == doc_id,
            DocumentVersion.state == "draft",
        )
        .with_for_update()
    )
    if draft is None:
        raise Conflict("There is no editable draft.")
    if draft.author_id != user.id:
        raise Forbidden("Only the draft's author can edit its response structure.")
    item = service.latest_set(db, user, doc_id)
    if item is None:
        raise NotFound("No extracted RFP.")
    if item.status != "ready":
        raise Conflict("Wait for the extraction to finish.")
    current = service.stored_structure(db, user, item)
    if str(change.expected_head) != current["head"]:
        raise Conflict("The response structure changed. Reload before saving.")
    snapshot = edited_snapshot(
        current, change, {g["id"] for g in service.group_list(db, user, item)}
    )
    row = StructureRevision(
        org_id=user.org_id,
        set_id=item.id,
        revision=current["revision"] + 1,
        author_id=user.id,
        data=snapshot,
    )
    db.add(row)
    db.flush()
    result = {
        **snapshot,
        "head": str(row.id),
        "revision": row.revision,
        "metadata": current["metadata"],
    }
    db.commit()
    return result
