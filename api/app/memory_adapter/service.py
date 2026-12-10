import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import lru_cache
from uuid import UUID

from app.auth.session import SessionUser
from app.config import get_settings
from app.errors import NotFound
from app.memory_adapter.backends.base import Backend, OwnedEvidence
from app.memory_adapter.errors import MemoryUnavailable, Unsupported
from app.memory_adapter.schemas import Capabilities, Evidence, EvidenceQuery

log = logging.getLogger(__name__)
# A timed-out call keeps its worker until the backend's own client timeout ends it
# (lite: the Qdrant client timeout). cancel() only stops calls that haven't started.
_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="memory")


@lru_cache
def get_backend() -> Backend:
    settings = get_settings()
    # USE_FAKES=true (the default, and always in tests) wins: no Qdrant or model downloads.
    if settings.use_fakes or settings.memory_backend == "fake":
        from app.memory_adapter.backends.fake import FakeBackend

        return FakeBackend()
    from app.memory_adapter.backends.lite import build_backend

    return build_backend(settings)


def _call[T](operation: Callable[[], T]) -> T:
    future = _pool.submit(operation)
    try:
        return future.result(timeout=get_settings().memory_search_timeout_seconds)
    except (TimeoutError, ConnectionError):
        future.cancel()
        raise MemoryUnavailable() from None


def _owned(org_id: UUID, rows: list[OwnedEvidence]) -> list[Evidence]:
    today = datetime.now(UTC).date()
    visible = []
    for owner, item in rows:
        if owner != org_id:
            log.warning("memory_owner_mismatch %s", item.evidence_id)
        elif item.kind in ("document", "fact"):
            current_fact = (
                item.kind == "fact"
                and item.state == "current"
                and item.valid_from is not None
                and item.valid_from <= today
                and (item.valid_to is None or today <= item.valid_to)
            )
            visible.append(
                item.model_copy(
                    update={
                        "temporal": "current" if current_fact else "historical",
                        "quote": "" if item.state == "deleted" else item.quote,
                    }
                )
            )
    return visible


def search(user: SessionUser, query: EvidenceQuery) -> list[Evidence]:
    rows = _call(lambda: get_backend().search(user.org_id, query))
    return [
        item
        for item in _owned(user.org_id, rows)
        if item.kind in query.kinds
        and item.state != "deleted"
        and (item.state == "current" or query.include_superseded)
        and (not query.source_ids or item.source_id in query.source_ids)
    ][: query.top_k]


def get_evidence(user: SessionUser, ids: list[str]) -> list[Evidence]:
    rows = _call(lambda: get_backend().get(user.org_id, ids))
    return [item for item in _owned(user.org_id, rows) if item.evidence_id in ids]


def capabilities() -> Capabilities:
    return _call(lambda: get_backend().capabilities())


def page_image(user: SessionUser, evidence_id: str) -> bytes:
    items = get_evidence(user, [evidence_id])
    if not items:
        raise NotFound("evidence")
    if not capabilities().page_images:
        raise Unsupported()
    return _call(lambda: get_backend().page_image(user.org_id, items[0]))
