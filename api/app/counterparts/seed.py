"""Synthetic counterparts for the Alpha and Beta demo organizations.

Run with the dev users: `uv run python -m app.auth.seed` (from `api/`). Safe to run again:
fixed ids mean existing rows are left as they are.
"""

import uuid

from sqlalchemy.orm import Session

from app.auth.seed import ALPHA_ID, BETA_ID
from app.counterparts.models import Counterpart

COUNTERPARTS = [
    # (id, org_id, name): synthetic companies only.
    (uuid.UUID("00000000-0000-4000-8000-00000000c001"), ALPHA_ID, "Beta Manufacturing"),
    (uuid.UUID("00000000-0000-4000-8000-00000000c002"), BETA_ID, "Alpha Systems"),
]


def seed(db: Session) -> None:
    for counterpart_id, org_id, name in COUNTERPARTS:
        if db.get(Counterpart, counterpart_id) is None:
            db.add(Counterpart(id=counterpart_id, org_id=org_id, name=name))
    db.flush()
