from collections.abc import Iterator
from contextlib import contextmanager
from filecmp import cmp
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile
from uuid import UUID

import pymupdf
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from app.config import Settings
from app.errors import Conflict, NotFound
from app.memory_adapter.backends.base import OwnedEvidence
from app.memory_adapter.backends.lite.models import FastEmbedBm25, FastEmbedReranker, make_dense
from app.memory_adapter.backends.lite.parse import parse_pdf
from app.memory_adapter.backends.lite.schemas import Filters, PassageHit
from app.memory_adapter.backends.lite.store import QdrantMemory, SourceInfo
from app.memory_adapter.errors import MemoryUnavailable
from app.memory_adapter.schemas import Capabilities, Evidence, EvidenceQuery


@contextmanager
def _qdrant_errors_as_unavailable() -> Iterator[None]:
    try:
        yield
    except (ResponseHandlingException, UnexpectedResponse):
        raise MemoryUnavailable() from None


def _to_owned_evidence(hit: PassageHit) -> OwnedEvidence:
    return hit.org_id, Evidence(
        evidence_id=hit.passage_id,
        kind=hit.kind,
        source_id=hit.source_id,
        source_title=hit.source_title,
        version_number=hit.version_number,
        state="superseded" if hit.version_state == "superseded" else "current",
        location=f"p. {hit.page_start}",
        page=hit.page_start,
        bbox=hit.bbox,
        quote=hit.quote,
        heading_path=hit.heading_path,
        doc_date=hit.doc_date,
        temporal="historical",
        score=hit.score,
    )


class LiteBackend:
    def __init__(self, store: QdrantMemory, files: Path) -> None:
        self.store = store
        self.files = files

    def _path(self, org_id: UUID, source_id: str, version: int | None) -> Path:
        key = sha256(source_id.encode()).hexdigest()
        return self.files / org_id.hex / f"{key}-v{version}.pdf"

    def index_pdf(self, org_id: UUID, info: SourceInfo, pdf: Path) -> int:
        path = self._path(org_id, info.source_id, info.version)
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            staged = Path(stream.name)
        try:
            copyfile(pdf, staged)
            passages = parse_pdf(staged)
            # Publish complete bytes without replacing a citation won by another writer.
            try:
                path.hardlink_to(staged)
            except FileExistsError:
                if not cmp(staged, path, shallow=False):
                    raise Conflict("A changed PDF needs a new source version") from None
            # Keep the immutable file if indexing fails. A retry can finish publication.
            return self.store.index(org_id, info, passages)
        finally:
            staged.unlink(missing_ok=True)

    def search(self, org_id: UUID, query: EvidenceQuery) -> list[OwnedEvidence]:
        if "document" not in query.kinds:
            return []
        filters = Filters(source_ids=query.source_ids, include_superseded=query.include_superseded)
        with _qdrant_errors_as_unavailable():
            return [
                _to_owned_evidence(hit)
                for hit in self.store.search(org_id, query.text, query.top_k, filters)
            ]

    def get(self, org_id: UUID, ids: list[str]) -> list[OwnedEvidence]:
        found = []
        for ident in ids:
            with _qdrant_errors_as_unavailable():
                hit = self.store.get(org_id, ident)
            if hit:
                found.append(_to_owned_evidence(hit))
        return found

    def capabilities(self) -> Capabilities:
        return Capabilities(page_images=True, bbox=True, facts=False)

    def page_image(self, org_id: UUID, evidence: Evidence) -> bytes:
        path = self._path(org_id, evidence.source_id, evidence.version_number)
        if not path.is_file() or evidence.page is None:
            raise NotFound("evidence")
        with pymupdf.open(path) as pdf:
            page = pdf[evidence.page - 1]
            if evidence.bbox:
                page.draw_rect(evidence.bbox, color=(1, 0, 0), width=2)
            return page.get_pixmap().tobytes("png")


def build_backend(settings: Settings) -> LiteBackend:
    reranker = (
        None if settings.memory_reranker == "none" else FastEmbedReranker(settings.memory_reranker)
    )
    store = QdrantMemory(
        QdrantClient(url=settings.qdrant_url, timeout=settings.memory_search_timeout_seconds),
        make_dense(settings.memory_dense_model),
        FastEmbedBm25(),
        reranker,
    )
    return LiteBackend(store, settings.memory_files_dir)
