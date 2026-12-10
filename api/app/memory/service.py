"""The Memory API other modules call. The organization always comes from the user (rule 1).

    from app.memory import service as memory
    hits = memory.search(user, "What is our standard onboarding time?")

With `USE_FAKES=true` (the default, and always in tests) this is `FakeMemory`. Otherwise
it is `QdrantMemory` on the Qdrant server in `QDRANT_URL`, with free local models.
"""

from functools import lru_cache
from typing import Protocol
from uuid import UUID

from app.auth.session import SessionUser
from app.config import get_settings
from app.memory.schemas import Evidence, Filters


class Memory(Protocol):
    def search(
        self, org_id: UUID, query: str, k: int = 8, filters: Filters | None = None
    ) -> list[Evidence]: ...

    def get(self, org_id: UUID, passage_id: str) -> Evidence | None: ...


class NotFound(Exception):
    pass


def search(
    user: SessionUser, query: str, k: int = 8, filters: Filters | None = None
) -> list[Evidence]:
    return get_memory().search(user.org_id, query, k, filters)


def get_evidence(user: SessionUser, passage_id: str) -> Evidence:
    evidence = get_memory().get(user.org_id, passage_id)
    if evidence is None:  # also when it belongs to another organization: never say which
        raise NotFound("evidence")
    return evidence


@lru_cache
def get_memory() -> Memory:
    settings = get_settings()
    if settings.use_fakes:
        from app.memory.fake import FakeMemory

        return FakeMemory()
    return build_qdrant_memory(
        settings.memory_dense_model, settings.memory_reranker, url=settings.qdrant_url
    )


def build_qdrant_memory(dense_model: str, reranker: str, *, url: str):
    """Real Memory. Model names are FastEmbed names; reranker "none" turns reranking off."""
    from qdrant_client import QdrantClient

    from app.memory.models import FastEmbedBm25, FastEmbedDense, FastEmbedReranker
    from app.memory.store import QdrantMemory

    return QdrantMemory(
        QdrantClient(url=url),
        FastEmbedDense(dense_model),
        FastEmbedBm25(),
        None if reranker == "none" else FastEmbedReranker(reranker),
    )
