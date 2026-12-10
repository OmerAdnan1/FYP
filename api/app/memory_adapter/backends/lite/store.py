"""Memory on Qdrant: one collection per organization, hybrid search, versions.

Isolation is enforced twice (M4 plan, D2): each organization has its own collection,
and every query also filters on `org_id`. Only Memory backends talk to Qdrant.
"""

import uuid
from dataclasses import dataclass
from datetime import date

from qdrant_client import QdrantClient, models

from app.memory_adapter.backends.lite.models import DenseModel, Reranker, SparseModel
from app.memory_adapter.backends.lite.parse import Passage
from app.memory_adapter.backends.lite.schemas import Filters, PassageHit

DENSE = "dense"
SPARSE = "bm25"
CANDIDATES = 20  # fused hits handed to the reranker
PASSAGE_NAMESPACE = uuid.UUID("6f0f3c1e-6a43-4c38-9d2b-6e1f5a0c4b10")


@dataclass
class SourceInfo:
    source_id: str
    title: str
    version: int
    doc_date: date | None


class QdrantMemory:
    def __init__(
        self,
        client: QdrantClient,
        dense: DenseModel,
        sparse: SparseModel,
        reranker: Reranker | None = None,
        mode: str = "hybrid",  # "dense" or "sparse" only for the eval's comparisons
    ) -> None:
        self.client = client
        self.mode = mode
        self.dense = dense
        self.sparse = sparse
        self.reranker = reranker

    # ---- indexing -------------------------------------------------------------

    def index(self, org_id: uuid.UUID, source: SourceInfo, passages: list[Passage]) -> int:
        """Add one version of a source. Older versions turn `superseded` only at the end,
        so they stay searchable while this one is being written."""
        collection = self._ensure_collection(org_id)
        texts = [passage.text for passage in passages]
        dense_vectors = self.dense.passages(texts)
        sparse_vectors = self.sparse.passages(texts)
        points = [
            models.PointStruct(
                id=_passage_id(org_id, source, number),
                vector={DENSE: dense_vectors[number], SPARSE: sparse_vectors[number]},
                payload=_payload(org_id, source, passage, state="processing"),
            )
            for number, passage in enumerate(passages)
        ]
        # Replaying an immutable version must never turn searchable points back to processing.
        self.client.upsert(
            collection, points=points, wait=True, update_mode=models.UpdateMode.INSERT_ONLY
        )
        if self._has_newer(org_id, source):
            # A newer version is already in: this one goes straight to superseded.
            self._set_state(org_id, source.source_id, "superseded", version=source.version)
        else:
            self._set_state(org_id, source.source_id, "ready", version=source.version)
            self._set_state(org_id, source.source_id, "superseded", older_than=source.version)
        return len(points)

    # ---- reading ---------------------------------------------------------------

    def search(
        self, org_id: uuid.UUID, query: str, k: int = 8, filters: Filters | None = None
    ) -> list[PassageHit]:
        filters = filters or Filters()
        collection = _collection(org_id)
        if self.client.collection_exists(collection):
            self._check_dense_size(collection)
        else:
            return []
        query = query[:500]
        condition = _search_filter(org_id, filters)
        hits = self.client.query_points(
            collection,
            prefetch=self._prefetch(query, condition),
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=CANDIDATES if self.reranker else k,
            with_payload=True,
        ).points
        ranked = [(hit.score, hit) for hit in hits]
        if self.reranker and hits:
            scores = self.reranker.scores(query, [hit.payload["text"] for hit in hits])
            ranked = sorted(zip(scores, hits, strict=True), key=lambda pair: -pair[0])
        return [_evidence(str(hit.id), hit.payload, score) for score, hit in ranked[:k]]

    def get(self, org_id: uuid.UUID, passage_id: str) -> PassageHit | None:
        collection = _collection(org_id)
        if self.client.collection_exists(collection):
            self._check_dense_size(collection)
        else:
            return None
        try:
            found = self.client.retrieve(collection, ids=[passage_id], with_payload=True)
        except ValueError:  # not a valid point id
            return None
        if (
            not found
            or found[0].payload.get("kind") != "document"
            or found[0].payload.get("org_id") != str(org_id)
            or found[0].payload.get("state") not in ("ready", "superseded")
        ):
            return None
        return _evidence(passage_id, found[0].payload, None)

    # ---- helpers ---------------------------------------------------------------

    def _prefetch(self, query: str, condition: models.Filter) -> list[models.Prefetch]:
        prefetch = []
        if self.mode in ("hybrid", "dense"):
            prefetch.append(
                models.Prefetch(
                    query=self.dense.query(query), using=DENSE, filter=condition, limit=50
                )
            )
        if self.mode in ("hybrid", "sparse"):
            prefetch.append(
                models.Prefetch(
                    query=self.sparse.query(query), using=SPARSE, filter=condition, limit=50
                )
            )
        return prefetch

    def _ensure_collection(self, org_id: uuid.UUID) -> str:
        collection = _collection(org_id)
        if self.client.collection_exists(collection):
            self._check_dense_size(collection)
        else:
            self.client.create_collection(
                collection,
                vectors_config={
                    DENSE: models.VectorParams(
                        size=self.dense.size, distance=models.Distance.COSINE
                    )
                },
                sparse_vectors_config={
                    SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)
                },
            )
            self.client.create_payload_index(
                collection,
                "org_id",
                models.KeywordIndexParams(type=models.KeywordIndexType.KEYWORD, is_tenant=True),
            )
            for field in ("source_id", "state"):
                self.client.create_payload_index(
                    collection, field, models.PayloadSchemaType.KEYWORD
                )
        return collection

    def _check_dense_size(self, collection: str) -> None:
        # Switching embedding models changes the vector size; Qdrant would reject every write.
        stored = self.client.get_collection(collection).config.params.vectors[DENSE].size
        if stored != self.dense.size:
            raise ValueError(
                f"{collection} holds {stored}-d vectors but {self.dense.name} makes "
                f"{self.dense.size}-d ones. Delete the collection and index again."
            )

    def _has_newer(self, org_id: uuid.UUID, source: SourceInfo) -> bool:
        newer = models.Filter(
            must=[
                _match("org_id", str(org_id)),
                _match("source_id", source.source_id),
                _match("state", "ready"),
                models.FieldCondition(key="version_number", range=models.Range(gt=source.version)),
            ]
        )
        return self.client.count(_collection(org_id), count_filter=newer).count > 0

    def _set_state(
        self,
        org_id: uuid.UUID,
        source_id: str,
        state: str,
        *,
        version: int | None = None,
        older_than: int | None = None,
    ) -> None:
        must = [
            _match("org_id", str(org_id)),
            _match("source_id", source_id),
        ]
        if version is not None:
            must.append(_match("version_number", version))
        if older_than is not None:
            must.append(
                models.FieldCondition(key="version_number", range=models.Range(lt=older_than))
            )
        self.client.set_payload(
            _collection(org_id),
            payload={"state": state},
            points=models.Filter(must=must),
            wait=True,
        )


def _collection(org_id: uuid.UUID) -> str:
    return f"evidence_{org_id.hex}"


def _passage_id(org_id: uuid.UUID, source: SourceInfo, number: int) -> str:
    # Stable: indexing the same version again overwrites instead of duplicating.
    return str(
        uuid.uuid5(PASSAGE_NAMESPACE, f"{org_id}/{source.source_id}/v{source.version}/{number}")
    )


def _match(key: str, value: str | int) -> models.FieldCondition:
    return models.FieldCondition(key=key, match=models.MatchValue(value=value))


def _search_filter(org_id: uuid.UUID, filters: Filters) -> models.Filter:
    states = ["ready", "superseded"] if filters.include_superseded else ["ready"]
    must = [
        _match("org_id", str(org_id)),
        _match("kind", "document"),
        models.FieldCondition(key="state", match=models.MatchAny(any=states)),
    ]
    if filters.source_ids:
        must.append(
            models.FieldCondition(key="source_id", match=models.MatchAny(any=filters.source_ids))
        )
    return models.Filter(must=must)


def _payload(org_id: uuid.UUID, source: SourceInfo, passage: Passage, state: str) -> dict:
    return {
        "org_id": str(org_id),
        "kind": "document",
        "source_id": source.source_id,
        "source_title": source.title,
        "version_number": source.version,
        "doc_date": source.doc_date.isoformat() if source.doc_date else None,
        "state": state,
        "page_start": passage.page_start,
        "page_end": passage.page_end,
        "bbox": passage.bbox,
        "heading_path": passage.heading_path,
        "text": passage.text,
    }


def _evidence(passage_id: str, payload: dict, score: float | None) -> PassageHit:
    return PassageHit(
        org_id=payload["org_id"],
        passage_id=passage_id,
        source_id=payload["source_id"],
        source_title=payload["source_title"],
        version_number=payload["version_number"],
        version_state=payload["state"] if payload["state"] == "superseded" else "ready",
        page_start=payload["page_start"],
        page_end=payload["page_end"],
        bbox=payload["bbox"],
        quote=payload["text"],
        heading_path=payload["heading_path"],
        doc_date=payload["doc_date"],
        score=score,
    )
