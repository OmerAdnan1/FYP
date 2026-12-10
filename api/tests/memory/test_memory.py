"""Memory Lite: parsing, isolation, versions and the fake. No database, no model download:
Qdrant runs in-process (":memory:") with the hash models."""

import ast
import uuid
from pathlib import Path

import pytest
from qdrant_client import QdrantClient

from app.auth.seed import ALPHA_ID, BETA_ID
from app.auth.session import SessionUser
from app.config import REPO_ROOT
from app.memory_adapter import service
from app.memory_adapter.backends.fake import FakeBackend
from app.memory_adapter.backends.lite.models import HashDense, HashSparse
from app.memory_adapter.backends.lite.parse import parse_pdf
from app.memory_adapter.backends.lite.schemas import Filters
from app.memory_adapter.backends.lite.store import QdrantMemory, SourceInfo
from app.memory_adapter.backends.seed import SeedSource, load_sources, render_pdf
from app.memory_adapter.schemas import EvidenceQuery

ONBOARDING = "Standard onboarding of a new client takes six weeks"


def _source(stem: str, org: str = "alpha") -> SeedSource:
    return next(s for s in load_sources() if s.path.stem == stem and s.path.parent.name == org)


def _index(memory: QdrantMemory, source: SeedSource, tmp_path: Path) -> None:
    pdf = render_pdf(source.body, tmp_path / f"{source.org_id}-{source.path.stem}.pdf")
    info = SourceInfo(source.source_id, source.title, source.version, source.doc_date)
    memory.index(source.org_id, info, parse_pdf(pdf))


@pytest.fixture
def memory() -> QdrantMemory:
    return QdrantMemory(QdrantClient(":memory:"), HashDense(), HashSparse())


def test_passages_keep_page_bbox_and_heading_path(tmp_path: Path) -> None:
    pdf = render_pdf(_source("delivery-policy-v3").body, tmp_path / "policy.pdf")
    passages = parse_pdf(pdf)
    onboarding = next(p for p in passages if ONBOARDING in p.text)
    assert onboarding.page_start == 1
    assert onboarding.heading_path[-1] == "3.2 Onboarding time"
    assert len(onboarding.bbox) == 4 and onboarding.bbox[2] > onboarding.bbox[0]


def test_search_finds_the_onboarding_passage(memory: QdrantMemory, tmp_path: Path) -> None:
    _index(memory, _source("delivery-policy-v3"), tmp_path)
    hits = memory.search(ALPHA_ID, "What is our standard onboarding time?", k=3)
    assert any(ONBOARDING in hit.quote and hit.page_start == 1 for hit in hits)
    assert all(hit.temporal == "historical" for hit in hits)


def test_beta_never_sees_alpha_passages(memory: QdrantMemory, tmp_path: Path) -> None:
    _index(memory, _source("delivery-policy-v3"), tmp_path)
    _index(memory, _source("company-profile", "beta"), tmp_path)
    alpha_hit = memory.search(ALPHA_ID, ONBOARDING, k=1)[0]

    beta_hits = memory.search(BETA_ID, ONBOARDING, k=50)

    assert beta_hits, "Beta has its own copy of the sentence"
    assert all(hit.source_id == "company-profile" for hit in beta_hits)
    assert alpha_hit.passage_id not in {hit.passage_id for hit in beta_hits}
    assert memory.get(BETA_ID, alpha_hit.passage_id) is None
    assert memory.get(ALPHA_ID, alpha_hit.passage_id) is not None


def test_an_org_with_nothing_indexed_gets_nothing(memory: QdrantMemory) -> None:
    assert memory.search(uuid.uuid4(), "onboarding") == []


def test_new_version_supersedes_the_old_one(memory: QdrantMemory, tmp_path: Path) -> None:
    _index(memory, _source("delivery-policy-v3"), tmp_path)
    _index(memory, _source("delivery-policy-v4"), tmp_path)
    query = "parallel running period extended transition"

    current = memory.search(ALPHA_ID, query, k=20)
    everything = memory.search(ALPHA_ID, query, k=40, filters=Filters(include_superseded=True))

    assert {hit.version_number for hit in current} == {4}
    assert {hit.version_state for hit in everything if hit.version_number == 3} == {"superseded"}


def test_an_old_version_indexed_late_does_not_replace_the_new_one(
    memory: QdrantMemory, tmp_path: Path
) -> None:
    _index(memory, _source("delivery-policy-v4"), tmp_path)
    _index(memory, _source("delivery-policy-v3"), tmp_path)
    hits = memory.search(ALPHA_ID, "parallel running", k=20)
    assert {hit.version_number for hit in hits} == {4}


def test_indexing_twice_does_not_duplicate(memory: QdrantMemory, tmp_path: Path) -> None:
    _index(memory, _source("support-sla"), tmp_path)
    first = len(memory.search(ALPHA_ID, "priority response resolution", k=50))
    _index(memory, _source("support-sla"), tmp_path)
    assert len(memory.search(ALPHA_ID, "priority response resolution", k=50)) == first


def test_fake_answers_from_the_newest_version_and_keeps_orgs_apart() -> None:
    fake = FakeBackend()
    hits = [
        hit
        for _, hit in fake.search(
            ALPHA_ID, EvidenceQuery(text="What is our standard onboarding time?", top_k=3)
        )
    ]
    assert hits[0].source_id == "delivery-policy" and hits[0].version_number == 4
    assert all(
        hit.source_id == "company-profile"
        for _, hit in fake.search(BETA_ID, EvidenceQuery(text=ONBOARDING))
    )
    assert fake.get(BETA_ID, [hits[0].evidence_id]) == []


def test_get_evidence_from_another_org_is_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeBackend()
    monkeypatch.setattr(service, "get_backend", lambda: fake)
    alpha = SessionUser(uuid.uuid4(), ALPHA_ID, "Alpha", "A", "a@alpha.example", "author")
    beta = SessionUser(uuid.uuid4(), BETA_ID, "Beta", "B", "b@beta.example", "author")
    passage_id = service.search(alpha, EvidenceQuery(text="onboarding six weeks"))[0].evidence_id

    assert service.get_evidence(alpha, [passage_id])[0].evidence_id == passage_id
    assert service.get_evidence(beta, [passage_id]) == []


def test_only_memory_talks_to_qdrant() -> None:
    offenders = []
    # engine/ too: M5 and M7 live there and must reach Memory only through the adapter.
    code = [
        *(REPO_ROOT / "api" / "app").rglob("*.py"),
        *(REPO_ROOT / "engine" / "src").rglob("*.py"),
    ]
    for path in code:
        if path.is_relative_to(REPO_ROOT / "api/app/memory_adapter/backends"):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            if any(
                name.startswith(("qdrant_client", "fastembed", "pymupdf", "kb")) for name in names
            ):
                offenders.append(str(path))
    assert offenders == []


def test_switching_embedding_size_on_an_existing_collection_fails_clearly(
    tmp_path: Path,
) -> None:
    client = QdrantClient(":memory:")
    _index(QdrantMemory(client, HashDense(), HashSparse()), _source("support-sla"), tmp_path)
    smaller = HashDense()
    smaller.size = 128
    with pytest.raises(ValueError, match="Delete the collection"):
        _index(QdrantMemory(client, smaller, HashSparse()), _source("support-sla"), tmp_path)
