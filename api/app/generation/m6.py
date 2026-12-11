"""Read the current M6 requirements and response outline in the worker's transaction."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.generation.sources import RequirementSource, SourceUnavailable
from app.requirements import service
from app.requirements.models import RequirementRow
from quorum_contracts.requirements import ResponseStructure
from quorum_engine.drafting.outline import Outline, build_outline
from quorum_engine.drafting.types import Requirement


def tender_inputs(
    db: Session,
    user: SessionUser,
    document_id: UUID,
    outline: Outline,
    fallback: RequirementSource | None,
):
    if not any(entry.from_requirements for entry in outline.sections):
        return [], build_outline(outline, [])[0]
    item = service.latest_set(db, user, document_id)
    if not item:
        if fallback is None:
            raise SourceUnavailable("requirements_unavailable")
        items = fallback.requirements(user, document_id)
        return items, build_outline(outline, items)[0]
    if item.status != "ready":
        raise SourceUnavailable("requirements_unavailable")
    groups = service.group_list(db, user, item)
    by_group = {g["id"]: [] for g in groups}
    by_group[None] = []
    rows = db.scalars(
        select(RequirementRow.data)
        .where(
            RequirementRow.org_id == user.org_id,
            RequirementRow.set_id == item.id,
            RequirementRow.status == "active",
        )
        .order_by(RequirementRow.position, RequirementRow.id)
    )
    for row in rows:
        if row["kind"] == "content" and not row.get("not_applicable"):
            group = row.get("group_id")
            by_group[group if group in by_group else None].append(row)
    requirements = []
    names = {g["id"]: g["name"] for g in groups}
    for group, members in by_group.items():
        for r in members:
            requirements.append(
                Requirement(id=r["id"], text=r["text"], group=names.get(group, "Other"))
            )
    structure = ResponseStructure.model_validate(service.stored_structure(db, user, item))
    ids = {group: [r["id"] for r in members] for group, members in by_group.items()}
    sections, _ = build_outline(outline, requirements, response=structure, group_members=ids)
    return requirements, sections
