import json
from pathlib import Path
from uuid import uuid4

import pytest
from qdrant_client import QdrantClient

from app.auth.seed import ALPHA_ID, BETA_ID
from app.memory_adapter.backends.fake import FakeBackend
from app.memory_adapter.backends.lite import LiteBackend
from app.memory_adapter.backends.lite.models import HashDense, HashSparse
from app.memory_adapter.backends.lite.store import QdrantMemory, SourceInfo
from app.memory_adapter.backends.seed import EVIDENCE_DIR, load_sources, render_pdf
from app.memory_adapter.schemas import EvidenceQuery


@pytest.fixture(params=["fake", "lite"])
def backend(request, tmp_path):
    if request.param == "fake":
        return FakeBackend()
    store = QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())
    lite = LiteBackend(store, tmp_path / "files")
    for source in load_sources():
        pdf = render_pdf(source.body, tmp_path / "source.pdf")
        info = SourceInfo(source.source_id, source.title, source.version, source.doc_date)
        lite.index_pdf(source.org_id, info, pdf)
    return lite


def test_backend_isolation_versions_and_capabilities(backend):
    query = EvidenceQuery(text="standard onboarding time", source_ids=["delivery-policy"])
    owner, hit = backend.search(ALPHA_ID, query)[0]
    assert owner == ALPHA_ID and hit.version_number == 4
    assert backend.get(BETA_ID, [hit.evidence_id]) == []
    assert backend.search(BETA_ID, query) == []
    assert backend.search(uuid4(), query) == []
    if backend.capabilities().page_images:
        assert hit.bbox
        assert backend.page_image(owner, hit).startswith(b"\x89PNG")
    old = backend.search(
        ALPHA_ID, query.model_copy(update={"include_superseded": True, "top_k": 20})
    )
    old_id = next(item.evidence_id for _, item in old if item.version_number == 3)
    assert backend.get(ALPHA_ID, [old_id])[0][1].state == "superseded"


def test_expected_source_in_top_three(backend):
    questions = json.loads((EVIDENCE_DIR / "smoke.json").read_text())["questions"]
    correct = 0
    for question in questions:
        hits = backend.search(ALPHA_ID, EvidenceQuery(text=question["q"], top_k=3))
        correct += any(
            item.source_id == question["source"]
            and item.version_number == question.get("version", item.version_number)
            for _, item in hits
        )
    assert correct >= 8, f"{correct}/{len(questions)} in top three"


def test_failed_reindex_keeps_previous_citation_image(tmp_path, monkeypatch):
    store = QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())
    lite = LiteBackend(store, tmp_path / "files")
    info = SourceInfo("policy", "Policy", 1, None)
    original = render_pdf("# Scope\n\nStandard onboarding.", tmp_path / "original.pdf")
    lite.index_pdf(ALPHA_ID, info, original)
    owner, hit = lite.search(ALPHA_ID, EvidenceQuery(text="onboarding"))[0]
    before = lite.page_image(owner, hit)

    def offline(*args, **kwargs):
        raise ConnectionError()

    monkeypatch.setattr(store, "index", offline)
    with pytest.raises(ConnectionError):
        lite.index_pdf(ALPHA_ID, info, original)
    assert lite.page_image(owner, hit) == before


def test_same_seed_twice_has_stable_unique_ids():
    sources = load_sources()
    query = EvidenceQuery(text="standard onboarding time")
    first = FakeBackend(sources).search(ALPHA_ID, query)
    replayed = FakeBackend(sources + sources).search(ALPHA_ID, query)
    assert [hit.evidence_id for _, hit in replayed] == [hit.evidence_id for _, hit in first]


@pytest.mark.parametrize("backend", ["lite"], indirect=True)
def test_lite_never_returns_non_company_kind(backend):
    query = EvidenceQuery(text="onboarding", top_k=1)
    owner, hit = backend.search(ALPHA_ID, query)[0]
    backend.store.client.set_payload(
        f"evidence_{owner.hex}", payload={"kind": "rfp"}, points=[hit.evidence_id]
    )
    assert backend.get(owner, [hit.evidence_id]) == []
    assert all(item.evidence_id != hit.evidence_id for _, item in backend.search(owner, query))


def test_source_version_keeps_its_citation_pdf(tmp_path):
    store = QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())
    lite = LiteBackend(store, tmp_path / "files")
    info = SourceInfo("policy", "Policy", 1, None)
    text = "# Policy\n\nStandard onboarding.\n\n# Rules\n\nWeekend support."
    original = render_pdf(text, tmp_path / "original.pdf")
    first_count = lite.index_pdf(ALPHA_ID, info, original)
    owner, hit = lite.search(ALPHA_ID, EvidenceQuery(text="weekend"))[0]
    before = lite.page_image(owner, hit)
    replay = render_pdf(text, tmp_path / "retry.pdf")
    assert lite.index_pdf(ALPHA_ID, info, replay) == first_count
    shorter = render_pdf("# Policy\n\nNew policy.", tmp_path / "short.pdf")
    with pytest.raises(ValueError, match="version"):
        lite.index_pdf(ALPHA_ID, info, shorter)
    assert lite.get(owner, [hit.evidence_id])[0][1].quote == hit.quote
    assert lite.page_image(owner, hit) == before


def test_pdf_is_available_as_soon_as_passages_are_published(tmp_path, monkeypatch):
    store = QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())
    lite = LiteBackend(store, tmp_path / "files")
    publish = store.index

    def publish_and_read(org_id, info, passages):
        count = publish(org_id, info, passages)
        owner, hit = lite.search(org_id, EvidenceQuery(text="onboarding"))[0]
        assert lite.page_image(owner, hit).startswith(b"\x89PNG")
        return count

    monkeypatch.setattr(store, "index", publish_and_read)
    source = render_pdf("# Scope\n\nStandard onboarding.", tmp_path / "source.pdf")
    assert lite.index_pdf(ALPHA_ID, SourceInfo("policy", "Policy", 1, None), source) > 0


def test_failed_pdf_publication_keeps_current_version_until_retry(tmp_path, monkeypatch):
    store = QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())
    lite = LiteBackend(store, tmp_path / "files")
    old = render_pdf("# Scope\n\nStandard onboarding.", tmp_path / "old.pdf")
    new = render_pdf("# Scope\n\nRevised onboarding.", tmp_path / "new.pdf")
    lite.index_pdf(ALPHA_ID, SourceInfo("policy", "Policy", 1, None), old)
    info = SourceInfo("policy", "Policy", 2, None)

    def disk_full(*args):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "hardlink_to", disk_full)
        with pytest.raises(OSError, match="disk full"):
            lite.index_pdf(ALPHA_ID, info, new)
    query = EvidenceQuery(text="onboarding")
    owner, current = lite.search(ALPHA_ID, query)[0]
    assert current.version_number == 1
    assert lite.page_image(owner, current).startswith(b"\x89PNG")
    lite.index_pdf(ALPHA_ID, info, new)
    assert lite.search(ALPHA_ID, query)[0][1].version_number == 2


def test_failed_identical_retry_keeps_ready_passages(tmp_path, monkeypatch):
    store = QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())
    lite = LiteBackend(store, tmp_path / "files")
    info = SourceInfo("policy", "Policy", 1, None)
    source = render_pdf("# Scope\n\nStandard onboarding.", tmp_path / "source.pdf")
    lite.index_pdf(ALPHA_ID, info, source)
    query = EvidenceQuery(text="onboarding")
    before = lite.search(ALPHA_ID, query)

    def offline(*args):
        raise ConnectionError()

    with monkeypatch.context() as patch:
        patch.setattr(store, "_has_newer", offline)
        with pytest.raises(ConnectionError):
            lite.index_pdf(ALPHA_ID, info, source)
    assert lite.search(ALPHA_ID, query) == before
