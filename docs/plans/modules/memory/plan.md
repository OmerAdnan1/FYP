# M4 Memory adapter and evidence: plan

- **Status:** Draft (a person sets Approved; the team approves the contract part)
- **Module:** M4 Memory adapter (`docs/contract.md` §8 M4; build guide card M4)
- **Jira:** KAN-5 (subtasks KAN-27 to KAN-31, KAN-37 to KAN-40)
- **Repo home when adopted:** `docs/plans/modules/memory/plan.md` (replaces `M4-memory-adapter.pdf` of 7 Dec)
- **Written:** 2026-12-10
- **Built from:**
  - Omer's 7 Dec plan (`M4-memory-adapter.pdf`);
  - the repo (`dev` c58b77b; PRs #16, #21 and #24) and the build guide's M4 card;
  - the 5 Oct audit of the Agentic-RAG knowledge base (`handoff/08-existing-code.md`);
  - Khazin's meeting plan (#20);
  - fresh research (section 13).

This is a plan only. No code was written, and nothing in the repo or on the laptop was changed.

---

## 1. What M4 is

M4 is the only door from Quorum to company knowledge. Documentation (M5, M6, M7, M8, M10, M11) and Meeting call it. Nothing else touches Qdrant, the parser or `kb/`.

It answers one question: *"what does this organization's approved evidence say about X, and exactly where?"* Every answer is a list of `Evidence`. Each item carries what's needed to cite it (source, version, page, quote) and to open it at that page with the passage highlighted. It never returns a draft, an RFP or another organization's text.

**Done at the demo (7 Dec plan + build guide):**
- "What is our standard onboarding time?" returns the six-week passage from *Delivery policy v3* with its page. The page opens with the passage highlighted.
- Uploading v4 keeps v3 searchable until v4 is ready; then v3 shows as superseded.
- Organization B gets nothing from organization A (tests green).
- 10 smoke questions return the expected source in the top 3, and the hit rate is recorded honestly.
- A fact promoted by a reviewer (M11 or Meeting) is found with its dates.
- No paid API is called.

## 2. What changed since the 7 Dec plan, and why

| # | 7 Dec plan | This plan | Why |
|---|---|---|---|
| 1 | Step 3: move the KB code under `kb/` and get its tests green | **Don't block on the KB.** Build parse → chunk → index in `api/app/memory/ingest/`, following the KB's *design*: PyMuPDF4LLM, plus Docling for tables; heading-aware chunks with page and bbox; hybrid search, RRF and a reranker. Import KB files only if someone gets the code in this week | The KB isn't on Omer's PC or on GitHub. It's on "a team machine" (`C:\Work\AI\Agentic-RAG`). Most of it is a LangGraph Q&A agent with paid LLM calls that M4 doesn't need. The parts M4 needs (`pdf_processor`, `chunk_metadata`) are small |
| 2 | Embedding: BGE-M3 or nomic-embed-text | **`BAAI/bge-large-en-v1.5` by default; BGE-M3 is the challenger** in the smoke test | Project memory records that BGE-M3 was dropped for bge-large-en-v1.5: the pipeline is English only and dense only, and the RTX 3050 has little memory. Let the 10 questions decide, and record the result in ADR-0010 |
| 3 | Evidence contract (14 fields), while the repo's contract.md has 6 | **The 7 Dec shape, plus `kind`, and `valid_from`/`valid_to` for facts.** contract.md gets updated to match | The 7 Dec fields are the ones the done-when needs: version, page, bbox, `temporal` (report §4.1.3) and `deleted`. The repo's shorter shape came before that plan (build guide open decision 3) |
| 4 | — | **Add `add_fact`** (promoted facts with a validity period) | The build guide's M4 card needs it, and so do M11 ("promote to Memory") and Meeting ("approved outcomes become memory") |
| 5 | RFP stored in M4 as `kind = rfp` and left out of search by `exclude_kinds` | **M4 stores and parses the RFP (for page images) but never puts it in the evidence index.** `search()` can't return it, whatever the filters | A caller can forget a filter. "Not in the index" can't be forgotten. M6 still gets parsing and page images from M4 |
| 6 | One collection + mandatory filter ("later: one collection per org") | **One collection per organization now (ADR-0001), plus the filter** | ADR-0001 and `kb/README.md` already say one per organization. With two demo organizations it costs nothing, and a forgotten filter can't leak data |
| 7 | Limits 50 MB, 500 pages | Same | Report limits |

Everything else in the 7 Dec plan stands: data model, ingest flow, search flow, evidence panel, isolation tests, fake, demo set and risks.

## 3. Where things stand (checked 2026-12-10)

| Item | State |
|---|---|
| `api/app/memory/`, `contracts/` types | Not created |
| `kb/` | Only a README placeholder (`kb/storage/` is ignored by git; ruff skips `kb/`) |
| Qdrant | In `docker-compose.yml` (server v1.20.3); nothing uses it yet |
| Agentic-RAG KB (5 Oct audit) | 49 Python files. Uses paid OpenAI `text-embedding-3-large` (3072-d) and a hosted reranker. No organization boundary. Parser cache keyed partly by file name. No DOCX branch. OCR off. 53 loader tests, 2 failing because of a fixture bug. **The code can't be reached from here** |
| July pipeline (Omer's own, `RAG_project` on GitHub) | Routes Docling → PyMuPDF → Tesseract; `<!--PAGE:n-->` markers; page → heading → 512-token chunks; idempotent `uuid5` ids |
| GitHub Issue for M4 | None. AGENTS.md needs one per piece of work |

## 4. Decisions (each needs a yes)

| # | Decision | Recommendation |
|---|---|---|
| D1 | Evidence shape | The 7 Dec shape, plus `kind` and fact dates (section 5) |
| D2 | Collections | One per organization (`evidence_<org_id>`), plus a mandatory `org_id` filter and an `is_tenant` index on `org_id` |
| D3 | Embedder | `bge-large-en-v1.5` (1024-d, 512 tokens) behind an `Embedder` interface; BGE-M3 as challenger; recorded in ADR-0010 |
| D4 | Keyword search | Qdrant's built-in BM25 (`Qdrant/bm25` sparse vector with the IDF modifier) instead of a separate BM25 index. Dense top-50 and BM25 top-50 are fused with RRF in one `query_points` call |
| D5 | Reranker | A cross-encoder on the top 20. Try `bge-reranker-base` and `bge-reranker-v2-m3`, and keep whichever wins the smoke test while staying under 2 s per search on the laptop |
| D6 | Who may add sources | Reviewers only, and an upload counts as approved (`approved_by`, `approved_at`). Authors can upload `counterpart` and `rfp` sources, which are never evidence |
| D7 | DOCX | Convert to PDF with LibreOffice once at upload and cache it, so every source has pages and a bbox. Without LibreOffice: parse the DOCX with Docling, set `page = null`, and cite the heading path |
| D8 | Where models run | The worker embeds in batches on the GPU in `fp16`. The API embeds the single query on CPU in `fp32`, or on the GPU if it fits. `Embedder` refuses `fp16` without CUDA |
| D9 | The KB | Reuse its design now; import its code later (section 2, row 1) |

## 5. Contract (one team PR, before any code)

```python
class Evidence(BaseModel):  # contracts/evidence.py
    passage_id: str  # = Qdrant point id
    kind: Literal["document", "fact"]
    source_id: str
    source_title: str
    version_id: str | None  # None for a fact
    version_number: int | None
    version_state: Literal["ready", "superseded"]
    page_start: int | None
    page_end: int | None
    bbox: list[float] | None  # [x0, y0, x1, y1] on page_start
    quote: str  # empty when deleted
    heading_path: list[str]
    doc_date: date | None
    temporal: Literal[
        "historical", "current"
    ]  # report §4.1.3: document values are historical; facts are current
    valid_from: date | None = None  # facts only
    valid_to: date | None = None
    score: float | None = None  # search only
    deleted: bool = False


class Filters(BaseModel):
    source_ids: list[str] = []
    counterpart_id: str | None = None
    include_superseded: bool = False
    kinds: list[Literal["document", "fact"]] = ["document", "fact"]


class PromotedFact(BaseModel):
    statement: str  # 1–1,000 chars
    origin: Literal["document_version", "meeting_outcome"]
    origin_id: str
    origin_anchor: str | None  # section key + span, or transcript line
    valid_from: date
    valid_to: date | None = None
```

**Python API (`app.memory.service`).** The organization always comes from `user` (rule 1). A call without a user raises an error.

| Function | Returns |
|---|---|
| `upload_source(user, file, kind, title, counterpart_id=None, source_id=None)` | `SourceVersion` and a Job (`ingest_source`) |
| `get_status(user, version_id)` | `SourceVersion` |
| `search(user, query, k=8, filters=Filters())` | `list[Evidence]`: company documents and facts only, never `rfp` or `counterpart` |
| `get_evidence(user, passage_id)` | `Evidence`. A superseded passage still opens; a deleted one returns `deleted=True` and no quote |
| `page_image(user, version_id, page, highlight_bbox=None)` | PNG (M6 uses it for RFP pages too) |
| `parse_pages(user, version_id)` | Parsed blocks (text, page, bbox, heading, block type) for M6's segmenter |
| `add_fact(user, fact)` | `Evidence` (reviewers only) |
| `archive_source(user, source_id)` / `delete_source(user, source_id)` | None |

**HTTP routes:**
- `POST /memory/sources` (multipart) → 202 `JobOut`
- `GET /memory/sources`
- `GET /memory/sources/versions/{id}`
- `DELETE /memory/sources/{id}`
- `POST /memory/search`
- `GET /memory/evidence/{passage_id}`
- `GET /memory/versions/{id}/pages/{n}.png?bbox=`
- `POST /memory/facts`

Every route gets the Beta-cannot-see-Alpha test.

## 6. Design

### 6.1 Data (migration `memory_sources`)

The tables are named `source_*` so they don't clash with M2's `documents`.

| Table | Columns | Notes |
|---|---|---|
| `sources` | `id, org_id, title, kind (company, counterpart, rfp), counterpart_id, status (active, archived, deleted), created_by, created_at, deleted_at` | |
| `source_versions` | `id, org_id, source_id, number, blob_sha, mime, pages, state (processing, ready, failed, superseded), parser_version, embed_model, doc_date, approved_by, approved_at, uploaded_at, ready_at, error_code` | Unique `(source_id, number)` |
| `passages` | `id, org_id, source_version_id, ord, text, page_start, page_end, bbox jsonb, heading_path, content_type (text, table)` | Point id = `passages.id` = `uuid5(version_id, ord)` |
| `memory_facts` | `id, org_id, statement, origin, origin_id, origin_anchor, valid_from, valid_to, promoted_by, promoted_at` | |
| `blobs` | `sha256, size, mime, storage_key` | Files stored under `{MEMORY_DIR}/{org_id}/{sha256}` |

Passage text lives in PostgreSQL, as in the 7 Dec plan. The repo's "no text in PostgreSQL" rule is about Quorum's own document versions, which live in Git. Source passages have no Git home, and `get_evidence` shouldn't depend on Qdrant being up.

### 6.2 Ingest Job (`ingest_source`, payload `{version_id}`)

This is the 7 Dec flow, made concrete.

1. **Dedupe** by `(org_id, sha256)`. If the same bytes are already `ready`, reuse them and don't process again.
2. **Parse.** Convert DOCX to PDF (D7). Parse each page with PyMuPDF4LLM, use Docling for pages with tables, and run Tesseract only on pages with no text layer. Cache by `sha256 + parser_version`, which fixes the KB's file-name cache bug.
3. **Chunk** by page, then heading, then a 512-token cap, with a one-paragraph overlap. Keep `page_start`/`page_end`, `bbox` and `heading_path`. Tables stay whole up to the cap.
4. **Store and index.** Write `passages`. For `kind = company`, embed (dense and BM25) and upsert with payload `{org_id, passage_id, source_id, version_id, kind, state: "processing"}`. `rfp` and `counterpart` sources stop after `passages`: they are parsed but not indexed.
5. **Flip states in one step.** The new version's points become `ready` and the old version's become `superseded` (`set_payload` filtered by `version_id`), and the rows change to match.
6. **On failure,** delete this version's points and passages and set `state = failed` with a code (`parse_failed`, `too_large`, `embed_failed`, `qdrant_unavailable`). No partial index is left behind.

### 6.3 Search

```
query_points(evidence_<org>,
  prefetch=[dense top 50, bm25 top 50],
  query=RRF,
  filter: org_id == user.org_id AND state == ready (or also superseded)
          AND kind in filters.kinds AND (valid_to is null OR valid_to >= today),
  limit=20)
→ rerank 20 → top k → join passages / sources from PostgreSQL → Evidence[]
```

- The query is capped at 500 characters and never logged.
- **Fake** (`USE_FAKES=true`): as in the 7 Dec plan, `FakeMemory` returns canned `Evidence` from `seed/evidence/*.json`, keyed by keywords (onboarding, price, ISO, support hours and so on).

### 6.4 Evidence panel

- `page_image` renders the exact version's page with PyMuPDF and draws the stored bbox. If the bbox is missing, it falls back to `page.search_for(quote)`.
- A superseded version still opens, labelled, with the current version's id.
- A deleted source returns `deleted=True`, the deletion date and no content (UC-06 E1).

### 6.5 Rules that are easy to break

| Rule | How M4 keeps it |
|---|---|
| 1: organization from the session | One Qdrant collection per organization, plus the filter. The adapter raises without a user. Page images and blobs check `org_id`. A static test checks that nothing outside `app.memory` imports `qdrant_client` or `kb` |
| 5: approved content only | Only reviewer uploads and approved promotions are indexed. `add_fact` checks through `versions.service` that the origin version is `approved`, or that the meeting outcome is reviewer-approved |
| Provenance | `rfp` and `counterpart` sources are never in the index, so they can never be cited as company evidence |
| §4.1.3: temporal | Document passages are `historical`; only facts are `current`. M7 uses this to turn prices and dates into inputs |
| 8: logs | Ids, states, counts and timings only |

## 7. Demo evidence set (`seed/evidence/`, synthetic)

Each source is written in Markdown and rendered to PDF with Quarto, so pages and bboxes are real.

| Source | What it plants |
|---|---|
| *Delivery policy v3* | Six-week onboarding |
| *Delivery policy v4* | Uploaded live during the demo, to show superseding |
| *2024 price list* | The only place prices appear, so M7 must turn them into inputs |
| *Security policy* | No ISO certificate, which gives a gap |
| *Support SLA* | Support hours and response times |
| Two case studies | Past delivery figures |
| Sales deck | "Four weeks" onboarding: the conflict for M5 and Meeting |
| Beta profile | One sentence copied from Alpha, for the isolation test |

Every planted fact is listed in `seed/evidence/facts.md` for M12. `seed/evidence/smoke.json` holds the 10 questions, each with its expected source and page.

## 8. Phases

Each phase becomes a GitHub Issue with the Jira key in its body.

| # | Phase | Jira | Done when | Size |
|---|---|---|---|---|
| 0 | Contract PR: `Evidence`, `Filters`, `PromotedFact` and `SourceVersion` in `contracts/`; contract.md §8 M4 and §9 updated; open decision 3 closed | KAN-27 | The team approves (CODEOWNERS) | 0.5 d |
| 1 | `app/memory/` interface, `FakeMemory` and `seed/evidence/*.json` | KAN-31 | M5, M6 and M7 can call `search` with fakes; the fake has a Beta-isolation test | 0.5 d |
| 2 | Tables and migration | KAN-29 | The migration runs up and down; the unique keys are tested | 0.5 d |
| 3 | Parser and chunker, following the KB design: content-hash cache, DOCX, OCR on textless pages. KAN-37 becomes "import the KB code if it becomes available" | KAN-37 | The seed PDFs parse into passages with page, bbox and heading; a DOCX gets pages through LibreOffice | 1 d |
| 4 | `Embedder` and `Reranker`, plus ADR-0010 | KAN-38 | No paid API is called; `fp16` is refused on CPU; the ADR records the smoke-test numbers | 0.5 d |
| 5 | Ingest Job with versions and clean failure | KAN-29 | Uploading v4 keeps v3 searchable until v4 is ready, then v3 is superseded; a failed upload leaves no points; the same file uploaded twice adds nothing | 1 d |
| 6 | Search with the org filter, filters, RRF and the reranker | KAN-27, KAN-28 | The onboarding question returns the six-week passage first; Beta searching Alpha's exact sentence gets only Beta's own copy; Beta asking for an Alpha `passage_id` gets 404 | 1 d |
| 7 | `get_evidence` and `page_image` with highlight; superseded and deleted handling | KAN-30 | The passage opens highlighted; a deleted source shows no text | 0.5 d |
| 8 | Upload and status routes, plus a minimal Sources screen (upload, list, state) | KAN-29 | An upload from the browser shows processing, then ready | 0.5 d |
| 9 | `add_fact` with validity dates | KAN-39 | Test F1 passes: a promoted fact is found with its dates, an expired one isn't, and one from a draft is refused | 0.5 d |
| 10 | Demo set indexed; smoke eval (`engine/evals/memory_smoke.py`) | KAN-31, KAN-40 | Top-3 hit rate and MRR recorded for dense only, hybrid, and hybrid with reranking, for both embedders | 1 d |

**Total: about 7.5 days.** Phases 0 and 1 unblock M5, M6 and M7, so do them first.

**If today is the only day for M4:** do phases 0 and 1, then write a script that indexes the seed PDFs and run the smoke test. The script covers phases 3, 4 and 6 without the Job or the tables. By this evening the other modules can call a real `search`, and you'll have a first hit rate.

## 9. Tests

| Id | Test |
|---|---|
| I1 | Beta never gets an Alpha passage, not even Alpha's exact sentence |
| I2 | Beta gets 404 on Alpha's evidence, page image and delete |
| I3 | Static check: nothing outside `app.memory` imports `qdrant_client` or `kb` |
| V1 | v3 is superseded only once v4 is ready |
| V2 | The same bytes uploaded twice give no new version |
| V3 | A Job killed and re-run leaves no duplicates |
| V4 | A failed upload leaves no points |
| D1 | A deleted source is skipped by search, and `get_evidence` returns `deleted` with no quote |
| F1 | Fact dates are honoured, and promotion from a draft is refused |
| R1 | An uploaded `rfp` source never comes back from `search`, whatever the filters |
| L1 | No query or passage text in the logs |
| Q1 | Smoke eval: numbers recorded, not a CI gate |
| P1 | Works offline once the models are downloaded (manual, once) |

In CI, use a hash-based fake `Embedder` and run Qdrant as a service container. Real models run only in the eval, because they are a 1.3 GB download.

## 10. Risks

| Risk | Mitigation |
|---|---|
| The KB code never arrives, or arrives needing paid APIs | D9: M4 doesn't depend on it. Time-box any import to half a day |
| Free embeddings retrieve worse than OpenAI (7 Dec risk) | Hybrid BM25 plus a reranker; measure on the 10 questions; switch the embedder by config |
| 4 GB of VRAM can't hold the models in two processes | D8: embed the query and rerank on CPU in `fp32`. Measure it; the target is under 2 s per search |
| `fp16` on CPU by accident (a multi-hour hang, seen before) | `Embedder` checks for CUDA, and a unit test covers it |
| Windows Qdrant local-mode lock | Always use the Docker server (`QDRANT_URL`), never `path=` |
| The Evidence shape changes after M5 or M7 start | Phase 0 first; only additive changes after that |

## 11. Open questions for you

1. Use the 7 Dec Evidence shape, plus `kind` and fact dates, and update contract.md to match?
2. Build parse and chunk in `app/memory/` now instead of waiting for the Agentic-RAG code? And who has `C:\Work\AI\Agentic-RAG`?
3. Keep the RFP out of the evidence index? M4 would still store and parse it.
4. Allow only reviewers to add company sources?

## 12. Sync notes found while planning

- Your laptop is clean, with nothing unpushed. Local `dev` is 10 commits behind `origin/dev`, so run `git switch dev && git pull` before branching for M4.
- The `dev-plan/` folder that the Jira tickets point to doesn't exist on the laptop or in the repo. The 7 Dec plans exist only as PDFs, in Downloads and on Jira. Once approved, this file replaces them in the repo.

## 13. Research notes

- **Qdrant multitenancy:** Qdrant recommends one collection with an `is_tenant` index for many small tenants, and separate collections "only when you have a limited number of tenants that need strict isolation", which is our case. <https://qdrant.tech/documentation/manage-data/multitenancy/>
- **Qdrant hybrid queries:** `prefetch` with dense plus `models.Document(text, model="Qdrant/bm25")`, fused with `Fusion.RRF`. The IDF modifier is set on the sparse vector. Server-side BM25 needs Qdrant 1.15.3 or later; the repo uses 1.20.3. <https://qdrant.tech/documentation/search-tuning/hybrid-search/>
- **PyPI versions on 2026-12-10:** qdrant-client 1.20.0, docling 2.157.0, sentence-transformers 6.3.0, FlagEmbedding 1.4.2, pymupdf 2.2.
- **Imported project memory:** bge-large-en-v1.5 chosen over BGE-M3; `fp16` on CPU hangs; use `query_points`; Windows Qdrant lock.

## Changes during build

- **2026-12-10, Memory Lite (branch `feat/m4-memory-lite`).** Omer asked for a working stand-in instead of the full plan, because there is no time to build the knowledge base now. No GitHub repo was worth importing: the candidates were whole chat apps with paid LLM steps. So Memory Lite uses Qdrant's own libraries directly.
  - **Built:**
    - `api/app/memory/` (parse, models, store, fake, service, cli);
    - `seed/evidence/` (9 Alpha sources, including two versions of the delivery policy, 2 Beta sources, `smoke.json`, `facts.md`);
    - 10 tests.
  - **Different from the plan:**
    - No PostgreSQL tables and no upload Job yet. Passage text lives in the Qdrant payload.
    - Parsing uses PyMuPDF text blocks only (no Docling or OCR).
    - Models run through FastEmbed (ONNX on CPU) instead of sentence-transformers.
    - `Evidence` lives in `app/memory/schemas.py` until the contract PR.
    - No routes, page images or `add_fact` yet.
  - **Kept from the plan:**
    - one Qdrant collection per organization, plus the `org_id` filter;
    - hybrid dense + BM25 with RRF, then the reranker;
    - old versions stay searchable until the new one is ready;
    - stable ids;
    - `temporal = historical`;
    - the fake for `USE_FAKES=true`.
  - **First numbers:** only with the hash models (the sandbox can't download models). Hit@3 0.9, MRR 0.75, no isolation leaks. The real-model numbers must be run on the laptop: `uv run python -m app.memory.cli eval --in-memory` (bge-large + bge-reranker-base), then the same with `--reranker none` and `--dense BAAI/bge-small-en-v1.5`.

## 14. Handoff

- **State:** plan drafted; not approved; no GitHub Issue yet.
- **Next:** answer section 11, open an Issue for phases 0 and 1, open the contract PR (shared with M6), then build the fake.
- **Watch out:** merge PR #16 before #24, because they conflict in `api/app/export/quarto.py`. ADRs 0004–0009 are taken or reserved, so M4 uses 0010 and M6 uses 0011.

- 2026-12-10: Optional OpenAI embeddings (`--dense openai/text-embedding-3-small`, or `MEMORY_DENSE_MODEL`), because the team has a key and the original KB used OpenAI. Free local bge stays the default; tests use hash models. Libraries: `openai` SDK (ADR-0003: official provider SDK with its own timeout/retries; considered raw httpx, rejected as more code). Qdrant now refuses to mix vector sizes in one collection and says to re-index.
