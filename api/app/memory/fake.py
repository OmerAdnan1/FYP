"""Fake Memory for `USE_FAKES=true`: no Qdrant, no models, same answers every time.

It reads the synthetic sources in `seed/evidence/` and scores paragraphs by shared words,
so M5, M6 and M7 can be built and tested before real search is running.
"""

import re
import uuid

from app.memory.schemas import Evidence, Filters
from app.memory.seed import SeedSource, load_sources

STOP_WORDS = {"the", "a", "an", "of", "to", "is", "our", "what", "how", "for", "in", "and", "do"}


class FakeMemory:
    def __init__(self, sources: list[SeedSource] | None = None) -> None:
        self._passages: list[tuple[uuid.UUID, Evidence]] = []
        sources = sources if sources is not None else load_sources()
        newest = _newest_versions(sources)
        for source in sources:
            state = (
                "ready"
                if newest[(source.org_id, source.source_id)] == source.version
                else "superseded"
            )
            for number, (headings, text) in enumerate(_paragraphs(source.body)):
                evidence = Evidence(
                    passage_id=str(uuid.uuid5(source.org_id, f"{source.path.name}/{number}")),
                    source_id=source.source_id,
                    source_title=source.title,
                    version_number=source.version,
                    version_state=state,
                    page_start=None,
                    page_end=None,
                    bbox=None,
                    quote=text,
                    heading_path=headings,
                    doc_date=source.doc_date,
                )
                self._passages.append((source.org_id, evidence))

    def search(
        self, org_id: uuid.UUID, query: str, k: int = 8, filters: Filters | None = None
    ) -> list[Evidence]:
        filters = filters or Filters()
        wanted = _words(query) - STOP_WORDS
        scored = []
        for owner, evidence in self._passages:
            if owner != org_id:
                continue
            if evidence.version_state == "superseded" and not filters.include_superseded:
                continue
            if filters.source_ids and evidence.source_id not in filters.source_ids:
                continue
            # Headings count too, as section titles often name the topic ("Onboarding time").
            overlap = len(wanted & _words(" ".join(evidence.heading_path) + " " + evidence.quote))
            if overlap:
                scored.append((overlap, evidence))
        scored.sort(key=lambda pair: -pair[0])
        return [
            evidence.model_copy(update={"score": float(score)}) for score, evidence in scored[:k]
        ]

    def get(self, org_id: uuid.UUID, passage_id: str) -> Evidence | None:
        for owner, evidence in self._passages:
            if owner == org_id and evidence.passage_id == passage_id:
                return evidence
        return None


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
