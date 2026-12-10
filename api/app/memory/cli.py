"""Load the synthetic evidence set into Memory, search it, and measure it.

Run from `api/` (Qdrant server from `docker compose up -d`, or `--in-memory` for none):

    uv run python -m app.memory.cli index
    uv run python -m app.memory.cli search "What is our standard onboarding time?"
    uv run python -m app.memory.cli eval --in-memory --dense BAAI/bge-small-en-v1.5
    uv run python -m app.memory.cli eval --in-memory --dense hash   # offline pipeline check
    uv run python -m app.memory.cli eval --in-memory --dense openai/text-embedding-3-small

The first run downloads the models (bge-large is about 1.3 GB) to the FastEmbed cache.
"""

import argparse
import json
import tempfile
import time
from pathlib import Path

from qdrant_client import QdrantClient

from app.config import get_settings
from app.memory.models import (
    FastEmbedBm25,
    FastEmbedReranker,
    HashDense,
    HashSparse,
    make_dense,
)
from app.memory.parse import parse_pdf
from app.memory.seed import EVIDENCE_DIR, ORG_FOLDERS, load_sources, render_pdf
from app.memory.store import QdrantMemory, SourceInfo


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["index", "search", "eval"])
    parser.add_argument("query", nargs="?", help="for search")
    parser.add_argument("--org", default="alpha", choices=list(ORG_FOLDERS))
    parser.add_argument("--in-memory", action="store_true", help="no Qdrant server needed")
    parser.add_argument("--dense", default=get_settings().memory_dense_model)
    parser.add_argument("--reranker", default=get_settings().memory_reranker)
    parser.add_argument("--mode", default="hybrid", choices=["hybrid", "dense", "sparse"])
    args = parser.parse_args()

    memory = build(args)
    if args.command == "index" or args.in_memory:
        index_seed(memory)
    if args.command == "search":
        for hit in memory.search(ORG_FOLDERS[args.org], args.query or "", k=5):
            print(
                f"{hit.score:7.3f}  {hit.source_id} v{hit.version_number} p{hit.page_start}  "
                f"{' > '.join(hit.heading_path[1:])}\n         {hit.quote[:160]}"
            )
    if args.command == "eval":
        print(json.dumps(evaluate(memory), indent=2))


def build(args: argparse.Namespace) -> QdrantMemory:
    client = (
        QdrantClient(":memory:") if args.in_memory else QdrantClient(url=get_settings().qdrant_url)
    )
    if args.dense == "hash":  # no model download: checks the pipeline, not search quality
        return QdrantMemory(client, HashDense(), HashSparse(), None, args.mode)
    reranker = None if args.reranker == "none" else FastEmbedReranker(args.reranker)
    return QdrantMemory(client, make_dense(args.dense), FastEmbedBm25(), reranker, args.mode)


def index_seed(memory: QdrantMemory) -> None:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as folder:
        # Oldest versions first, the way they would have been uploaded.
        for source in sorted(load_sources(), key=lambda item: item.version):
            pdf = render_pdf(source.body, Path(folder) / f"{source.org_id}-{source.path.stem}.pdf")
            info = SourceInfo(source.source_id, source.title, source.version, source.doc_date)
            count = memory.index(source.org_id, info, parse_pdf(pdf))
            print(f"indexed {source.path.parent.name}/{source.path.name}: {count} passages")
    print(f"indexing took {time.perf_counter() - started:.1f} s")


def evaluate(memory: QdrantMemory, smoke_file: Path = EVIDENCE_DIR / "smoke.json") -> dict:
    smoke = json.loads(smoke_file.read_text(encoding="utf-8"))
    org_id = ORG_FOLDERS[smoke["org"]]
    hit1 = hit3 = passage3 = 0
    reciprocal = 0.0
    misses = []
    seconds = []
    for item in smoke["questions"]:
        started = time.perf_counter()
        hits = memory.search(org_id, item["q"], k=3)
        seconds.append(time.perf_counter() - started)
        ranks = [n for n, hit in enumerate(hits, 1) if _right_source(hit, item)]
        hit1 += bool(ranks and ranks[0] == 1)
        hit3 += bool(ranks)
        reciprocal += 1 / ranks[0] if ranks else 0.0
        passage3 += any(item["phrase"].lower() in hit.quote.lower() for hit in hits)
        if not ranks:
            misses.append({"q": item["q"], "got": [hit.source_id for hit in hits]})
    leaks = 0
    for check in smoke["isolation"]:
        alpha_ids = {
            hit.passage_id
            for hit in memory.search(ORG_FOLDERS[check["must_not_return_org"]], check["q"], k=50)
        }
        leaks += sum(
            hit.passage_id in alpha_ids
            for hit in memory.search(ORG_FOLDERS[check["org"]], check["q"], k=50)
        )
    total = len(smoke["questions"])
    return {
        "setup": {
            "dense": memory.dense.name,
            "reranker": memory.reranker.name if memory.reranker else "none",
            "mode": memory.mode,
        },
        "questions": total,
        "source_hit_at_1": hit1 / total,
        "source_hit_at_3": hit3 / total,
        "mrr_at_3": round(reciprocal / total, 3),
        "passage_with_answer_in_top_3": passage3 / total,
        "isolation_leaks": leaks,
        "median_search_seconds": round(sorted(seconds)[total // 2], 3),
        "misses": misses,
    }


def _right_source(hit, item: dict) -> bool:
    return hit.source_id == item["source"] and hit.version_number == item.get(
        "version", hit.version_number
    )


if __name__ == "__main__":
    main()
