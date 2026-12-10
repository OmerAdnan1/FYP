"""Create the synthetic Alpha and Beta organizations and their dev users.

Run from `api/`: `uv run python -m app.auth.seed`. Safe to run again: fixed ids
mean existing rows are left as they are.
"""

import uuid

from sqlalchemy.orm import Session

from app.auth.models import Organization, Role, User
from app.db import SessionLocal

ALPHA_ID = uuid.UUID("00000000-0000-4000-8000-00000000a001")
BETA_ID = uuid.UUID("00000000-0000-4000-8000-00000000b001")

ORGANIZATIONS = [(ALPHA_ID, "Alpha"), (BETA_ID, "Beta")]


def _id(suffix: str) -> uuid.UUID:
    return uuid.UUID(f"00000000-0000-4000-8000-00000000{suffix}")


USERS = [
    # (id, org_id, name, email, role): synthetic people only.
    (_id("a101"), ALPHA_ID, "Alpha Author", "author@alpha.example", Role.AUTHOR),
    (_id("a102"), ALPHA_ID, "Alpha Reviewer", "reviewer@alpha.example", Role.REVIEWER),
    (_id("b101"), BETA_ID, "Beta Author", "author@beta.example", Role.AUTHOR),
    (_id("b102"), BETA_ID, "Beta Reviewer", "reviewer@beta.example", Role.REVIEWER),
]


def seed(db: Session) -> None:
    for org_id, name in ORGANIZATIONS:
        if db.get(Organization, org_id) is None:
            db.add(Organization(id=org_id, name=name))
    db.flush()
    for user_id, org_id, name, email, role in USERS:
        if db.get(User, user_id) is None:
            db.add(User(id=user_id, org_id=org_id, name=name, email=email, role=role))
    db.flush()


if __name__ == "__main__":
    # Imported here: the counterpart seed imports this module's org ids.
    from app.counterparts import seed as counterpart_seed

    with SessionLocal() as session:
        seed(session)
        counterpart_seed.seed(session)
        session.commit()
    print("Seeded Alpha and Beta dev users and counterparts.")
