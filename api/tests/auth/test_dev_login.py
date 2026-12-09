import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import Organization, User
from app.auth.seed import ALPHA_ID, BETA_ID, seed
from app.config import Settings
from app.main import create_app


def test_me_without_login_is_401(client: TestClient):
    assert client.get("/auth/me").status_code == 401


def test_dev_users_lists_users_with_their_org_and_role(
    client: TestClient, alpha_author: User, beta_author: User
):
    response = client.get("/auth/dev-users")

    assert response.status_code == 200
    users = {u["id"]: u for u in response.json()}
    assert users[str(alpha_author.id)]["org_name"] == "Alpha"
    assert users[str(alpha_author.id)]["role"] == "author"
    assert users[str(beta_author.id)]["org_name"] == "Beta"


def test_dev_login_starts_a_session_for_that_user(client: TestClient, alpha_reviewer: User, login):
    login(alpha_reviewer)

    me = client.get("/auth/me").json()

    assert me["id"] == str(alpha_reviewer.id)
    assert me["org_id"] == str(alpha_reviewer.org_id)
    assert me["org_name"] == "Alpha"
    assert me["role"] == "reviewer"


def test_dev_login_with_an_unknown_user_is_404(client: TestClient):
    response = client.post("/auth/dev-login", json={"user_id": str(uuid.uuid4())})

    assert response.status_code == 404
    assert client.get("/auth/me").status_code == 401


def test_logout_ends_the_session(client: TestClient, alpha_author: User, login):
    login(alpha_author)

    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_a_forged_session_cookie_is_ignored(client: TestClient, alpha_author: User, login):
    client.cookies.set("quorum_session", "eyJ1c2VyX2lkIjogIngifQ==.forged.signature")

    assert client.get("/auth/me").status_code == 401


def test_session_for_a_deleted_user_is_401(
    client: TestClient, db: Session, alpha_author: User, login
):
    login(alpha_author)
    db.delete(alpha_author)
    db.flush()

    assert client.get("/auth/me").status_code == 401


def test_dev_routes_do_not_exist_when_dev_login_is_off():
    app = create_app(Settings(dev_login=False, session_secret="s" * 32))

    with TestClient(app) as client:
        assert client.get("/auth/dev-users").status_code == 404
        assert (
            client.post("/auth/dev-login", json={"user_id": str(uuid.uuid4())}).status_code == 404
        )


def test_app_refuses_to_start_without_a_secret_when_dev_login_is_off():
    with pytest.raises(RuntimeError):
        create_app(Settings(dev_login=False, session_secret=None))


def test_seed_creates_alpha_and_beta_users_once(db: Session):
    seed(db)
    seed(db)

    orgs = db.scalars(select(Organization.name).where(Organization.id.in_([ALPHA_ID, BETA_ID])))
    assert sorted(orgs) == ["Alpha", "Beta"]
    user_count = db.scalar(
        select(func.count()).select_from(User).where(User.email.like("%@alpha.example"))
    )
    assert user_count == 2
