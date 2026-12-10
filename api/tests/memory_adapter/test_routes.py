from collections.abc import Callable

from fastapi.testclient import TestClient

from app.auth.seed import ALPHA_ID, BETA_ID
from app.auth.session import SessionUser, get_current_user
from app.config import Settings
from app.main import create_app


def _session(user: SessionUser) -> Callable[[], SessionUser]:
    return lambda: user


def test_search_bounds_source_filters():
    app = create_app(Settings(_env_file=None, dev_login=True))
    user = SessionUser(ALPHA_ID, ALPHA_ID, "Demo", "Author", "", "author")
    app.dependency_overrides[get_current_user] = _session(user)
    with TestClient(app) as client:
        for ids, expected in ((["x" * 256] * 100, 200), (["x"] * 101, 422), (["x" * 257], 422)):
            response = client.post("/memory/search", json={"text": "policy", "source_ids": ids})
            assert response.status_code == expected


def test_read_routes_follow_authenticated_organization():
    app = create_app(Settings(_env_file=None, dev_login=True))
    with TestClient(app) as client:
        assert client.get("/memory/capabilities").status_code == 401
        for org in (ALPHA_ID, BETA_ID):
            user = SessionUser(org, org, "Demo", "Author", "", "author")
            app.dependency_overrides[get_current_user] = _session(user)
            response = client.post(
                "/memory/search",
                json={"text": "standard onboarding time", "source_ids": ["delivery-policy"]},
            )
            assert response.status_code == 200
            if org == ALPHA_ID:
                ident = response.json()[0]["evidence_id"]
                assert (
                    client.get("/memory/evidence", params={"ids": ident}).json()[0]["evidence_id"]
                    == ident
                )
                assert client.get(f"/memory/evidence/{ident}/page.png").status_code == 501
            else:
                assert response.json() == []
                assert client.get("/memory/evidence", params={"ids": ident}).json() == []
                assert client.get(f"/memory/evidence/{ident}/page.png").status_code == 404
            assert client.get("/memory/capabilities").json() == {
                "page_images": False,
                "bbox": False,
                "facts": False,
            }


def test_connection_failure_returns_stable_503(monkeypatch):
    from app.memory_adapter import service

    class Offline:
        def search(self, org_id, query):
            raise ConnectionRefusedError("private transport detail")

    monkeypatch.setattr(service, "get_backend", Offline)
    app = create_app(Settings(_env_file=None, dev_login=True))
    app.dependency_overrides[get_current_user] = _session(
        SessionUser(ALPHA_ID, ALPHA_ID, "Alpha", "Author", "", "author")
    )
    with TestClient(app) as client:
        response = client.post("/memory/search", json={"text": "test"})
        assert response.status_code == 503
        assert response.json() == {"detail": "memory_unavailable"}
        assert client.get("/memory/evidence", params={"ids": "x" * 257}).status_code == 422
