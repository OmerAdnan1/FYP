"""Counterparts: each organization lists and adds the external companies it meets."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import seed as auth_seed
from app.auth.models import Organization, User
from app.auth.session import load_session_user
from app.counterparts import seed as counterpart_seed
from app.counterparts.models import Counterpart
from app.counterparts.service import add_counterpart
from app.errors import Conflict
from quorum_contracts.counterparts import CounterpartCreate


def test_add_and_list_counterparts(client: TestClient, alpha_author: User, login) -> None:
    login(alpha_author)

    added = client.post("/counterparts", json={"name": "  Beta Manufacturing  "})

    assert added.status_code == 201, added.text
    assert added.json()["name"] == "Beta Manufacturing"
    listed = client.get("/counterparts").json()
    assert [counterpart["name"] for counterpart in listed] == ["Beta Manufacturing"]


def test_counterpart_name_is_unique_per_org(
    client: TestClient, alpha_author: User, beta_author: User, login
) -> None:
    login(alpha_author)
    assert client.post("/counterparts", json={"name": "Gamma Ltd"}).status_code == 201

    duplicate = client.post("/counterparts", json={"name": "Gamma Ltd"})

    assert duplicate.status_code == 409
    # Another organization may use the same name for its own counterpart.
    login(beta_author)
    assert client.post("/counterparts", json={"name": "Gamma Ltd"}).status_code == 201


def test_blank_counterpart_name_is_refused(client: TestClient, alpha_author: User, login) -> None:
    login(alpha_author)

    assert client.post("/counterparts", json={"name": "   "}).status_code == 422


def test_beta_cannot_see_alpha_counterparts(
    client: TestClient, alpha_author: User, beta_author: User, login
) -> None:
    login(alpha_author)
    client.post("/counterparts", json={"name": "Beta Manufacturing"})

    login(beta_author)

    assert client.get("/counterparts").json() == []


def test_counterparts_need_login(client: TestClient) -> None:
    assert client.get("/counterparts").status_code == 401
    assert client.post("/counterparts", json={"name": "Gamma Ltd"}).status_code == 401


def test_seed_is_safe_to_run_twice(db: Session) -> None:
    auth_seed.seed(db)

    counterpart_seed.seed(db)
    counterpart_seed.seed(db)

    # Only the seeded rows are checked: the database may also hold counterparts people added.
    seeded_ids = [counterpart_id for counterpart_id, _, _ in counterpart_seed.COUNTERPARTS]
    seeded = db.execute(
        select(Counterpart.org_id, Counterpart.name).where(Counterpart.id.in_(seeded_ids))
    ).all()
    assert sorted(seeded) == sorted(
        [(auth_seed.ALPHA_ID, "Beta Manufacturing"), (auth_seed.BETA_ID, "Alpha Systems")]
    )
    same_name = db.scalar(
        select(func.count())
        .select_from(Counterpart)
        .where(Counterpart.org_id == auth_seed.ALPHA_ID, Counterpart.name == "Beta Manufacturing")
    )
    assert same_name == 1


def test_name_taken_at_the_same_moment_is_a_conflict(
    db: Session, alpha: Organization, alpha_author: User
) -> None:
    user = load_session_user(db, alpha_author.id)
    # Someone else's "Gamma Ltd", sent at the same moment: not yet written when ours is checked.
    db.add(Counterpart(org_id=alpha.id, name="Gamma Ltd"))

    with db.no_autoflush, pytest.raises(Conflict):
        add_counterpart(db, user, CounterpartCreate(name="Gamma Ltd"))
