"""Fake Memory for `USE_FAKES=true`: no Qdrant, no models, same answers every time.

It reads the synthetic sources in `seed/evidence/` and scores paragraphs by shared words,
so M5, M6 and M7 can be built and tested before real search is running.
"""

import re
import uuid

from app.memory_adapter.backends.base import OwnedEvidence
from app.memory_adapter.backends.seed import SeedSource, load_sources
from app.memory_adapter.errors import Unsupported
from app.memory_adapter.schemas import Capabilities, Evidence, EvidenceQuery

STOP_WORDS = {"the", "a", "an", "of", "to", "is", "our", "what", "how", "for", "in", "and", "do"}


class FakeBackend:
    def __init__(self, sources: list[SeedSource] | None = None) -> None:
        self._passages: list[tuple[uuid.UUID, Evidence]] = []
        sources = sources if sources is not None else load_sources()
        unique = {(s.org_id, s.source_id, s.version): s for s in sources}
        newest = _newest_versions(list(unique.values()))
        for source in unique.values():
            state = (
                "current"
                if newest[(source.org_id, source.source_id)] == source.version
                else "superseded"
            )
            for number, (headings, text) in enumerate(_paragraphs(source.body)):
                evidence = Evidence(
                    kind="document",
                    evidence_id=str(uuid.uuid5(source.org_id, f"{source.path.name}/{number}")),
                    source_id=source.source_id,
                    source_title=source.title,
                    version_number=source.version,
                    state=state,
                    location=" > ".join(headings) or source.title,
                    temporal="historical",
                    bbox=None,
                    quote=text,
                    heading_path=headings,
                    doc_date=source.doc_date,
                )
                self._passages.append((source.org_id, evidence))

    def search(self, org_id: uuid.UUID, query: EvidenceQuery) -> list[OwnedEvidence]:
        if "document" not in query.kinds:
            return []
        wanted = _words(query.text) - STOP_WORDS
        scored = []
        for owner, evidence in self._passages:
            if owner != org_id:
                continue
            if evidence.state == "superseded" and not query.include_superseded:
                continue
            if query.source_ids and evidence.source_id not in query.source_ids:
                continue
            # Headings count too, as section titles often name the topic ("Onboarding time").
            overlap = len(wanted & _words(" ".join(evidence.heading_path) + " " + evidence.quote))
            if overlap:
                scored.append((overlap, owner, evidence))
        scored.sort(key=lambda pair: -pair[0])
        return [
            (owner, evidence.model_copy(update={"score": float(score)}))
            for score, owner, evidence in scored[: query.top_k]
        ]

    def get(self, org_id: uuid.UUID, ids: list[str]) -> list[OwnedEvidence]:
        return [
            (owner, item)
            for owner, item in self._passages
            if owner == org_id and item.evidence_id in ids
        ]

    def capabilities(self) -> Capabilities:
        return Capabilities(page_images=False, bbox=False, facts=False)

    def page_image(self, org_id: uuid.UUID, evidence: Evidence) -> bytes:
        raise Unsupported()


def _newest_versions(sources: list[SeedSource]) -> dict[tuple[uuid.UUID, str], int]:
    newest: dict[tuple[uuid.UUID, str], int] = {}
    for source in sources:
        key = (source.org_id, source.source_id)
        newest[key] = max(newest.get(key, 0), source.version)
    return newest


def _paragraphs(markdown: str) -> list[tuple[list[str], str]]:
    headings: list[str] = []
    found = []
    for chunk in re.split(r"\n\s*\n", markdown.strip()):
        heading = re.match(r"^(#{1,3}) (.*)", chunk)
        if heading:
            level = len(heading.group(1)) - 1
            headings = headings[:level] + [heading.group(2).strip()]
            continue
        found.append((list(headings), " ".join(chunk.split())))
    return found


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))
