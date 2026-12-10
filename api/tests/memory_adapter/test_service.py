from uuid import UUID

from app.auth.seed import ALPHA_ID, BETA_ID
from app.auth.session import SessionUser
from app.memory_adapter import search, service
from app.memory_adapter.schemas import Evidence, EvidenceQuery


def test_search_checks_backend_ownership_and_logs_only_id(monkeypatch, caplog) -> None:
    user = SessionUser(BETA_ID, BETA_ID, "Beta", "Reviewer", "", "reviewer")
    passage = Evidence(
        evidence_id="alpha-hit",
        kind="document",
        source_id="policy",
        source_title="Policy",
        version_number=1,
        state="current",
        location="Scope",
        quote="private passage",
        temporal="historical",
    )

    class Backend:
        def search(self, org_id: UUID, query: EvidenceQuery):
            assert org_id == BETA_ID
            return [(ALPHA_ID, passage)]

    monkeypatch.setattr(service, "get_backend", Backend)
    assert search(user, EvidenceQuery(text="private question")) == []
    assert "alpha-hit" in caplog.text
    assert "private passage" not in caplog.text
    assert "private question" not in caplog.text


def test_seed_search_finds_latest_onboarding_policy() -> None:
    from app.memory_adapter.backends.fake import FakeBackend

    hits = FakeBackend().search(ALPHA_ID, EvidenceQuery(text="standard onboarding time"))
    owner, evidence = hits[0]
    assert owner == ALPHA_ID
    assert (evidence.source_id, evidence.version_number) == ("delivery-policy", 4)


def test_adapter_rechecks_provenance_and_document_dates(monkeypatch):
    user = SessionUser(BETA_ID, BETA_ID, "Beta", "Reviewer", "", "reviewer")
    doc = Evidence(
        evidence_id="policy",
        kind="document",
        source_id="company",
        source_title="Policy",
        version_number=1,
        state="current",
        location="Intro",
        quote="demo",
        temporal="current",
    )

    class Backend:
        def search(self, org_id, query):
            return [(org_id, doc.model_copy(update={"kind": "rfp"})), (org_id, doc)]

    monkeypatch.setattr(service, "get_backend", Backend)
    hits = search(user, EvidenceQuery(text="demo"))
    assert [(hit.evidence_id, hit.temporal) for hit in hits] == [("policy", "historical")]


def test_search_deadline_returns_while_backend_is_still_waiting(monkeypatch):
    from threading import Event
    from types import SimpleNamespace

    import pytest

    from app.memory_adapter.errors import MemoryUnavailable

    release = Event()

    class Backend:
        def search(self, org_id, query):
            release.wait(2)
            return []

    monkeypatch.setattr(service, "get_backend", Backend)
    monkeypatch.setattr(
        service, "get_settings", lambda: SimpleNamespace(memory_search_timeout_seconds=0.01)
    )
    try:
        with pytest.raises(MemoryUnavailable):
            search(
                SessionUser(BETA_ID, BETA_ID, "Beta", "Reviewer", "", "reviewer"),
                EvidenceQuery(text="demo"),
            )
    finally:
        release.set()
