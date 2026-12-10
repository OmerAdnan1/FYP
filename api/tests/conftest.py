import os

# Tests never make paid model calls, whatever the developer's .env says.
os.environ["USE_FAKES"] = "true"
os.environ["USE_REAL_MODEL"] = "false"
os.environ["DEV_LOGIN"] = "true"

from collections.abc import Callable, Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.auth.models import Organization, Role, User  # noqa: E402
from app.config import get_repos_dir  # noqa: E402
from app.db import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from quorum_engine import format_check  # noqa: E402


@pytest.fixture
def db() -> Iterator[Session]:
    """A session inside a transaction that is rolled back after the test.

    Needs the migrated database from DATABASE_URL (`cd api && uv run alembic upgrade head`).
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def pandoc() -> Path:
    """Saves run the format check, which needs Pandoc (bundled with Quarto)."""
    try:
        return format_check.find_pandoc()
    except format_check.PandocUnavailable:
        pytest.skip("Pandoc not installed (install Quarto)")


@pytest.fixture
def repos_dir(tmp_path: Path) -> Path:
    """Document Git repos for this test only."""
    return tmp_path / "repos"


@pytest.fixture
def client(db: Session, repos_dir: Path) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_repos_dir] = lambda: repos_dir
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _add_user(db: Session, org: Organization, name: str, role: Role) -> User:
    user = User(
        org_id=org.id, email=f"{name.lower()}@{org.name.lower()}.test", name=name, role=role
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def alpha(db: Session) -> Organization:
    org = Organization(name="Alpha")
    db.add(org)
    db.flush()
    return org


@pytest.fixture
def beta(db: Session) -> Organization:
    org = Organization(name="Beta")
    db.add(org)
    db.flush()
    return org


@pytest.fixture
def alpha_author(db: Session, alpha: Organization) -> User:
    return _add_user(db, alpha, "Aisha", Role.AUTHOR)


@pytest.fixture
def alpha_reviewer(db: Session, alpha: Organization) -> User:
    return _add_user(db, alpha, "Rehan", Role.REVIEWER)


@pytest.fixture
def beta_author(db: Session, beta: Organization) -> User:
    return _add_user(db, beta, "Bilal", Role.AUTHOR)


@pytest.fixture
def beta_reviewer(db: Session, beta: Organization) -> User:
    return _add_user(db, beta, "Bushra", Role.REVIEWER)


@pytest.fixture
def login(client: TestClient) -> Callable[[User], None]:
    """Log the test client in as a user, through the dev login route."""

    def log_in(user: User) -> None:
        response = client.post("/auth/dev-login", json={"user_id": str(user.id)})
        assert response.status_code == 200, response.text

    return log_in
