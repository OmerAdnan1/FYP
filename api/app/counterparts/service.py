"""List, add and look up an organization's counterparts. Every query filters on the user's org."""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.session import SessionUser
from app.counterparts.models import Counterpart
from app.errors import Conflict, NotFound
from quorum_contracts.counterparts import Counterpart as CounterpartOut
from quorum_contracts.counterparts import CounterpartCreate


def list_counterparts(db: Session, user: SessionUser) -> list[CounterpartOut]:
    rows = db.scalars(
        select(Counterpart).where(Counterpart.org_id == user.org_id).order_by(Counterpart.name)
    ).all()
    return [_to_out(row) for row in rows]


def add_counterpart(db: Session, user: SessionUser, body: CounterpartCreate) -> CounterpartOut:
    counterpart = Counterpart(org_id=user.org_id, name=body.name, created_by=user.id)
    # The unique (org_id, name) rule in the database is the one check: a look-up first could
    # miss the same name being added at the same moment.
    try:
        with db.begin_nested():
            db.add(counterpart)
    except IntegrityError:
        raise Conflict("A counterpart with this name already exists.") from None
    db.commit()
    return _to_out(counterpart)


def get_counterpart(db: Session, user: SessionUser, counterpart_id: uuid.UUID) -> Counterpart:
    """The user's own counterpart, or NotFound (also for another organization's)."""
    counterpart = db.scalar(
        select(Counterpart).where(
            Counterpart.org_id == user.org_id, Counterpart.id == counterpart_id
        )
    )
    if counterpart is None:
        raise NotFound("Counterpart not found.")
    return counterpart


def _to_out(counterpart: Counterpart) -> CounterpartOut:
    return CounterpartOut(id=counterpart.id, name=counterpart.name)
