"""An author's corrections to the extracted requirements (M6 ticket #41).

Rows are append-only. A correction marks the rows it changes "superseded" (the only change
a row ever gets) and adds new rows that record who made them, so "Show original" can always
show the first extraction. Every write names the revision it was based on; if the list
changed meanwhile it gets a 409 instead of overwriting someone's work. The rules match the
screen's own (`web/lib/projects/requirements.ts`).
"""

import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.errors import Conflict, NotFound
from app.requirements import service
from app.requirements.models import RequirementGroup, RequirementRow, RequirementSet
from quorum_contracts.requirements import Requirement

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Change(BaseModel):
    expected_revision: int


class Edit(_Change):
    action: Literal["edit"]
    id: str
    text: Text


class Split(_Change):
    action: Literal["split"]
    id: str
    parts: Annotated[list[Text], Field(min_length=2, max_length=5)]


class Merge(_Change):
    action: Literal["merge"]
    id: str  # the one kept
    other_id: str


class NotApplicable(_Change):
    action: Literal["not_applicable"]
    id: str
    reason: Text  # required: a blank reason is a 422


class Restore(_Change):
    action: Literal["restore"]
    id: str


class Keep(_Change):
    action: Literal["keep"]
    id: str


class Move(_Change):
    action: Literal["move"]
    id: str
    group_id: str


class Add(_Change):
    action: Literal["add"]
    text: Text
    group_id: str
    priority: Literal["must", "should", "may"]


Correction = Annotated[
    Edit | Split | Merge | NotApplicable | Restore | Keep | Move | Add,
    Field(discriminator="action"),
]


def correct(db: Session, user: SessionUser, doc_id: UUID, change: Correction) -> dict:
    service.require_author(user)
    service.get_document(db, user, doc_id)
    item = _locked_set(db, user, doc_id)
    if change.expected_revision != item.revision:
        raise Conflict("The requirements changed meanwhile. Reload them and try again.")
    rows = _active_rows(db, user, item)

    if isinstance(change, Add):
        _check_group(db, user, item, change.group_id)
        _add(db, user, item, change)
    elif isinstance(change, Merge):
        keep, other = _find(rows, change.id), _find(rows, change.other_id)
        if keep is other:
            raise Conflict("Pick another requirement to merge with.")
        merged = {
            **keep.data,
            "clause": f"{keep.data['clause']} + {other.data['clause']}",
            "text": f"{keep.data['text']} {other.data['text']}",
            "origin": "edited",
        }
        _replace(db, user, keep, [merged])
        other.status = "superseded"
    else:
        row = _find(rows, change.id)
        _replace(db, user, row, _changed(db, user, item, row.data, change))

    item.revision += 1
    db.commit()
    return service.get_requirements(db, user, doc_id)


def _changed(db, user, item, old: dict, change) -> list[dict]:
    """The new version(s) of one requirement."""
    match change:
        case Edit():
            # Split and added requirements keep saying so; an extracted one is now edited.
            origin = "edited" if old["origin"] == "extracted" else old["origin"]
            return [{**old, "text": change.text, "origin": origin}]
        case Split():
            return [
                {
                    **old,
                    "id": f"{old['id']}-{number}",
                    "clause": f"{old['clause']}-{number}",
                    "text": text,
                    "origin": "split",
                    "split_from": old["id"],
                }
                for number, text in enumerate(change.parts, start=1)
            ]
        case NotApplicable():
            return [{**old, "not_applicable": change.reason}]
        case Restore():
            return [{**old, "not_applicable": None}]
        case Keep():
            return [{**old, "kept_as_is": True}]
        case Move():
            _check_group(db, user, item, change.group_id)
            return [{**old, "group_id": change.group_id}]
    raise AssertionError(f"unhandled correction {change!r}")


def _replace(db: Session, user: SessionUser, row: RequirementRow, new: list[dict]) -> None:
    """Supersede `row` and add its new version(s) in the same place in the list."""
    row.status = "superseded"
    for data in new:
        _insert(db, user, row.set_id, row.position, data)


def _add(db: Session, user: SessionUser, item: RequirementSet, change: Add) -> None:
    # "Added 1", "Added 2", …, counted over every row ever made so a number is never reused.
    ids = db.scalars(
        select(RequirementRow.data["id"].astext).where(
            RequirementRow.org_id == user.org_id, RequirementRow.set_id == item.id
        )
    ).all()
    number = 1 + sum(1 for rid in ids if re.fullmatch(r"added-\d+", rid or ""))
    last = db.scalar(
        select(func.max(RequirementRow.position)).where(
            RequirementRow.org_id == user.org_id, RequirementRow.set_id == item.id
        )
    )
    data = {
        "id": f"added-{number}",
        "clause": f"Added {number}",
        "text": change.text,
        "kind": "content",
        "priority": change.priority,
        "group_id": change.group_id,
        "origin": "added",
        "source": None,
    }
    _insert(db, user, item.id, (last or 0) + 1, data)


def _insert(db: Session, user: SessionUser, set_id: UUID, position: int, data: dict) -> None:
    # Validate against the contract so a correction can never store a broken requirement.
    requirement = Requirement.model_validate({**data, "created_by": str(user.id)})
    db.add(
        RequirementRow(
            org_id=user.org_id,
            set_id=set_id,
            position=position,
            status="active",
            data=requirement.model_dump(mode="json"),
            created_by=user.id,
        )
    )


def _locked_set(db: Session, user: SessionUser, doc_id: UUID) -> RequirementSet:
    latest = service.latest_set(db, user, doc_id)
    if latest is None or latest.status != "ready":
        raise NotFound("No extracted requirements for this document.")
    # Locked so two corrections at once cannot both pass the revision check.
    return db.scalar(
        select(RequirementSet)
        .where(RequirementSet.org_id == user.org_id, RequirementSet.id == latest.id)
        .with_for_update()
    )


def _active_rows(db: Session, user: SessionUser, item: RequirementSet) -> list[RequirementRow]:
    return list(
        db.scalars(
            select(RequirementRow).where(
                RequirementRow.org_id == user.org_id,
                RequirementRow.set_id == item.id,
                RequirementRow.status == "active",
            )
        )
    )


def _find(rows: list[RequirementRow], requirement_id: str) -> RequirementRow:
    for row in rows:
        if row.data["id"] == requirement_id:
            return row
    raise NotFound("That requirement is not in the current list.")


def _check_group(db: Session, user: SessionUser, item: RequirementSet, group_id: str) -> None:
    try:
        wanted = UUID(group_id)
    except ValueError:
        raise NotFound("That group does not exist.") from None
    found = db.scalar(
        select(RequirementGroup.id).where(
            RequirementGroup.org_id == user.org_id,
            RequirementGroup.set_id == item.id,
            RequirementGroup.id == wanted,
        )
    )
    if found is None:
        raise NotFound("That group does not exist.")
