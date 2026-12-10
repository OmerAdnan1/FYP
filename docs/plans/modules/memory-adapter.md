# M4 Memory adapter: plan (adapter only)

- **Status:** Approved
- **Written:** 2026-12-10 (second version, adapter only; Omer's decisions in section 9 folded in). A person sets Approved; the team approves the contract part.
- **Issue:** #27
- **Module:** M4 Memory adapter (contract.md §8 M4; build guide card M4). **Jira:** KAN-5 (subtasks KAN-27 to KAN-31, KAN-37 to KAN-40).
- **Repo home:** `docs/plans/modules/memory-adapter.md`.
- **Replaces:** `docs/plans/modules/memory/plan.md` (the earlier 10 Dec draft, in which M4 also built the Memory itself). Its Memory parts now belong to the Memory module's own plan (`kb-build-plan.md`, kept outside the repo for now).
- Research only. No code is written for this plan.

---

## 1. What M4 is, and what it is not

**Memory** is its own module, on the same level as Documentation and Meeting. It ingests company documents and facts, and finds them again. It doesn't exist yet.

**M4 is the adapter:** the single, small door that Documentation uses to talk to Memory. Documentation code never knows which Memory is behind the door.

| M4 adapter does                                                                                                        | Memory does (not M4)                            |
| ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| Gives Documentation one stable API and one stable `Evidence` shape                                                   | Parsing, chunking, embedding, indexing, ranking |
| Takes `org_id` from the session and checks every result belongs to it (rule 1)                                       | Storing sources, versions and facts             |
| Enforces "approved company content only": never drafts (rule 5), never the RFP or counterparty files (provenance rule) | Deciding which version is current               |
| Maps whatever Memory returns into `Evidence`, and marks values as historical or current (rule 4)                     | Page images and boxes, if it supports them      |
| Timeouts, a clear `memory_unavailable` error, and logs with ids only (rules 7 and 8)                                 |                                                 |
| Picks the backend from config: **fake**, **lite** or **real**                                        |                                                 |
| A conformance test suite every backend must pass                                                                       |                                                 |

**Why build the adapter first:** M5, M7, M8 and M11 can be built and tested against the adapter today, using the fake. When the real Memory is ready, it plugs in by passing the same conformance tests, and nothing in Documentation changes.

**Done when:**

- M7 and M5 call only `app.memory_adapter` and get `Evidence`, with no Qdrant, `kb/` or model imports outside the backends (a test checks this).
- The same conformance suite passes on the **fake** and on the **lite** backend (Memory Lite, already on `feat/m4-memory-lite`).
- Org B gets nothing from org A through every adapter function and route.
- A draft or an RFP can't get into Memory through the adapter, and nothing from them comes back out.
- `MEMORY_BACKEND=fake|lite` switches backends with no code change. A short guide says how a real Memory plugs in.

## 2. Decisions

| #   | Decision                                                                               | Recommendation and why                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| --- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| A1  | **Two interfaces**                                                               | (1) The **adapter API** that Documentation calls, which takes `user`. (2) A **backend protocol** that each Memory implements, which takes an explicit `org_id`. Only the adapter turns a `user` into an `org_id`, so no backend can forget rule 1.                                                                                                                                                                                                                                                                                                   |
| A2  | **How the real Memory connects** (decided 2026-12-10: **its own service**) | The real Memory is a separate service with its own HTTP API. The adapter's main backend is `HttpBackend` (httpx, already in the repo). The backend protocol is still a Python `Protocol` with Pydantic in and out, so its shapes are exactly the service's JSON. **Service-to-service rules:** the adapter sends `org_id` from the session in a header over the internal network, with a shared service token (`MEMORY_SERVICE_TOKEN`). The browser never calls Memory directly. The service trusts only the adapter. Timeouts are set per call, as in A8. |
| A3  | **Evidence shape**                                                               | One `Evidence` for all callers. Optional fields stay `None` when a backend can't fill them (for example the fake has no bbox). See section 3.                                                                                                                                                                                                                                                                                                                                                                                                                        |
| A4  | **Capabilities**                                                                 | `capabilities()` returns flags such as `page_images`, `bbox` and `facts`. The UI hides "open the page" when the backend can't do it, instead of failing.                                                                                                                                                                                                                                                                                                                                                                                                         |
| A5  | **Write path**                                                                   | `add_source` accepts only a file uploaded by a person, or a version in state **Approved**. A Draft, Submitted or Returned version is refused (rule 5). An RFP never goes to Memory: M6 keeps it. `add_fact` needs a person, a validity start, and an origin (rule 9).                                                                                                                                                                                                                                                                                          |
| A6  | **Read filters the adapter always applies**                                      | `state = current` unless `include_superseded`; `kind in {document, fact}`; never `rfp` or `counterpart`. It filters again after the backend answers, so a buggy backend still can't leak data.                                                                                                                                                                                                                                                                                                                                                                 |
| A7  | **Historical or current**                                                        | Document passages are `temporal = "historical"`, and a fact with valid dates covering today is `"current"`. M7 uses this to force prices, dates and quantities into `input` blanks (rule 4).                                                                                                                                                                                                                                                                                                                                                                       |
| A8  | **Errors and limits**                                                            | Backend calls get a timeout (search 10 s, ingest status 5 s; set in config). After the timeout or a connection error the adapter raises `MemoryUnavailable` (Job code `memory_unavailable`); it does not retry the search. Another org's id raises `NotFound` (404, never 403).                                                                                                                                                                                                                                                                                    |
| A9  | **Evidence changed (for M11)**                                                   | `get_evidence(user, ids)` returns each item with its current `state` (current / superseded / deleted). M11 compares that with what the claim stored and shows "Evidence changed".                                                                                                                                                                                                                                                                                                                                                                                    |
| A10 | **Where the code lives**                                                         | `api/app/memory_adapter/`: the adapter, schemas, errors, routes and `backends/`. Memory Lite moves to `backends/lite/` unchanged. The real Memory is its own service (its own folder and process, for example `kb/` or `memory_service/`), reached only through `HttpBackend`.                                                                                                                                                                                                                                                                               |
| A11 | **RFP parsing moves to M6**                                                      | The earlier draft had M4 parse the RFP and render its pages for M6. Since M4 no longer parses anything, M6 parses its own RFP (Docling or PyMuPDF) and renders its own page images. Update the M6 plan to match.                                                                                                                                                                                                                                                                                                                                                         |

## 3. Contract (one team PR before code; `contracts/evidence.py`)

```python
class Evidence(BaseModel):
    evidence_id: str  # stable id from the backend
    kind: Literal["document", "fact"]
    source_id: str
    source_title: str
    version_number: int | None  # None for a fact
    state: Literal["current", "superseded", "deleted"]
    location: str  # display text: "p. 4", or a heading path when there are no pages
    page: int | None = None
    bbox: list[float] | None = None  # [x0, y0, x1, y1] on `page`, when the backend supports it
    quote: str  # empty when deleted
    heading_path: list[str] = []
    doc_date: date | None = None
    approved_at: datetime | None = None
    temporal: Literal["historical", "current"]
    valid_from: date | None = None  # facts only
    valid_to: date | None = None
    score: float | None = None  # search only


class EvidenceQuery(BaseModel):
    text: str  # 1–500 characters; longer is cut, never rejected
    top_k: int = 8  # 1–20
    source_ids: list[str] = []
    include_superseded: bool = False
    kinds: list[Literal["document", "fact"]] = ["document", "fact"]


class NewFact(BaseModel):
    statement: str  # 1–1,000 characters
    origin: Literal["document_version", "meeting_outcome", "manual"]
    origin_id: str | None
    valid_from: date
    valid_to: date | None = None
```

These fields are a superset of contract.md §4.5's `claims/*.json` evidence entries (`evidence_id`, `source_title`, `location`, `quote`), so M7 can copy them straight into claims.

**Adapter API** (`app.memory_adapter`; every function takes `user` and never `org_id`):

| Function                                                            | Returns                                                                       | Used by                                   |
| ------------------------------------------------------------------- | ----------------------------------------------------------------------------- | ----------------------------------------- |
| `search(user, query: EvidenceQuery)`                              | `list[Evidence]`                                                            | M5, M7, M10, Meeting                      |
| `get_evidence(user, ids: list[str])`                              | `list[Evidence]`, with current state; unknown or other-org ids are left out | M8 evidence panel, M11 "evidence changed" |
| `page_image(user, evidence_id)`                                   | PNG bytes with the box drawn, or `Unsupported`                              | M8                                        |
| `add_source(user, upload \| approved_version_id, title, doc_date)` | `{source_version_id, job_id}`                                               | Memory upload screen, M11                 |
| `source_status(user, source_version_id)`                          | `processing \| ready \| failed`                                               | Upload screen                             |
| `list_sources(user)`                                              | sources with versions and state                                               | Upload screen                             |
| `add_fact(user, fact: NewFact)`                                   | `Evidence` (kind `fact`)                                                  | M11, Meeting                              |
| `capabilities()`                                                  | flags                                                                         | Web                                       |

**Backend protocol** (`backends/base.py`; every method takes `org_id: UUID` first): `search`, `get`, `page_image`, `ingest`, `status`, `list_sources`, `add_fact`, `capabilities`. The signatures mirror the adapter's, with `org_id` in place of `user`.

**3b. Memory service API** (what the real Memory must serve; JSON bodies are the Pydantic models above; every call carries headers `X-Org-Id` and `Authorization: Bearer <MEMORY_SERVICE_TOKEN>`): `POST /v1/search`, `POST /v1/evidence:batchGet`, `GET /v1/evidence/{id}/page.png`, `POST /v1/sources` (multipart, 202), `GET /v1/sources`, `GET /v1/sources/versions/{id}`, `POST /v1/facts`, `GET /v1/capabilities`, plus the extra `POST /v1/records`, `GET /v1/records?q=` (section 10). The adapter publishes this as an OpenAPI file, `docs/memory-service-api.yaml`, so the Memory team builds against it.

**Adapter HTTP routes** (thin, for the web app): `POST /memory/search`, `GET /memory/evidence?ids=`, `GET /memory/evidence/{id}/page.png`, `POST /memory/sources` (202), `GET /memory/sources`, `GET /memory/sources/versions/{id}`, `POST /memory/facts`, `GET /memory/capabilities`. Each one gets the Beta-cannot-see-Alpha test.

## 4. Backends

| Backend  | What it is                                                                                                                                               | When                                                                                                                                              | Supports                                            |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| `fake` | Seed passages from `seed/evidence/`, word-overlap scoring, newest version current. Already written on `feat/m4-memory-lite` as `FakeMemory`        | Tests and CI (`USE_FAKES=true`), and front-end work                                                                                             | search, get, facts in memory; no page images        |
| `lite` | **Memory Lite**: PyMuPDF parse, Qdrant hybrid search with a reranker, one collection per org, version flip. Already built and tested on the branch | Local development and the first prototype, until the real Memory exists                                                                           | everything, including page + bbox                   |
| `http` | **The real Memory service** (decided). The same conformance suite runs against a test instance of the service                                      | When Memory is built (see `kb-build-plan.md`). Memory Lite can be wrapped as the first version of this service so the HTTP path is tested early | whatever the service declares in `capabilities()` |

**How a real Memory plugs in (the guide this plan ships):**

1. The Memory service implements the HTTP API in section 3b (the backend protocol as JSON).
2. Run the conformance suite with `MEMORY_BACKEND=http` and `MEMORY_SERVICE_URL=<url>` and make it pass.
3. Switch the setting. Documentation code doesn't change.

## 5. Conformance suite (`api/tests/memory_adapter/test_conformance.py`)

The same tests run once per backend (pytest parametrize). A backend that fails any of them can't be switched on.

1. Org B never sees org A's passages, through search, get or page image.
2. An empty org gets an empty list, not an error.
3. A new source version makes the old one `superseded`, but only after the new one is ready.
4. `get_evidence` on a superseded passage still returns it, with its state set.
5. Ids are stable: indexing the same file twice gives the same ids and no duplicates.
6. A query over 500 characters is cut, not rejected.
7. Seed smoke questions: the expected source is in the top 3 for at least 8 of 10 (the fake and lite both meet this today).
8. `capabilities()` is truthful: if `bbox` is true, every document result has one.

**Adapter-only tests** (backend is a stub):

- a backend that returns another org's item is filtered out and logged as an id-only warning;
- a Draft version is refused by `add_source`;
- an RFP kind is never returned;
- a timeout raises `MemoryUnavailable`;
- logs contain no query or quote text;
- the static import check: only `backends/` imports `qdrant_client`, `fastembed`, `pymupdf` or `kb`.

## 6. Phases (core about 4 days; extras 8a + 8b about 2.25 days; the prototype needs phases 0 to 4, about 2.5 days)

| #  | Work                                                                                                                                                                                                  | Done when                                                                                       | Est.   |
| -- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ------ |
| 0  | GitHub Issue; plan approved; contract PR (`Evidence`, `EvidenceQuery`, `NewFact`) agreed with Syed Saad (M7)                                                                                    | The PR is merged                                                                                | 0.5 d  |
| 1  | Adapter API, backend protocol, errors, config `MEMORY_BACKEND`                                                                                                                                      | The adapter tests above pass against a stub backend                                             | 0.5 d  |
| 2  | Fake backend (move `FakeMemory`) plus the conformance suite                                                                                                                                         | The suite passes on fake                                                                        | 0.5 d  |
| 3  | Lite backend (move Memory Lite into `backends/lite/` and map its results to `Evidence`)                                                                                                           | The suite passes on lite (in-memory Qdrant in CI)                                               | 0.5 d  |
| 4  | Routes: search, evidence, page image, capabilities; cross-org tests; regenerate `web/lib/api-types.ts`                                                                                              | Org B gets 404; M7 can call search on fake                                                      | 0.5 d  |
| 5  | Write path: `add_source` (upload or Approved version → backend ingest Job), `source_status`, `list_sources`                                                                                    | Uploading v4 supersedes v3 on lite; a Draft is refused                                          | 0.5 d  |
| 6  | `add_fact` (fake + lite store it as a `fact` passage with dates)                                                                                                                                  | A promoted fact is found with `temporal = current`                                            | 0.25 d |
| 7  | `HttpBackend` + `docs/memory-service-api.yaml` + a tiny test server that wraps the lite backend, so the conformance suite runs over HTTP; ADR-0010 (adapter, backends, Memory as its own service) | The suite passes on `http` against the test server; a missing or wrong service token gets 401 | 0.75 d |
| 8a | **Extra:** approval-time document record, decisions and suggested facts (section 10A)                                                                                                           | See 10A                                                                                         | 0.75 d |
| 8b | **Extra:** trigger change requests: flag stale, discrepancy, gap answer (section 10B)                                                                                                           | See 10B                                                                                         | 1.5 d  |

## 7. Who calls the adapter, and what they need first

| Caller                               | Needs                                                                                                                                                  | From phase |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------- |
| M7 writer (Syed Saad)                | `search`                                                                                                                                             | 1 (fake)   |
| M5 claim checker (Omer)              | `search`, `get_evidence`                                                                                                                           | 1          |
| M8 evidence panel (Syed Saad)        | `get_evidence`, `page_image`                                                                                                                       | 4          |
| M11 evidence changed / promote facts | `get_evidence`, `add_fact`                                                                                                                         | 4, 6       |
| Meeting (Khazin)                     | Not a caller: Khazin builds Meeting's own link to Memory (decided 2026-12-10). The Memory service API in 3b is shared, so both talk to the same Memory |            |

## 8. Risks

| Risk                                                | Mitigation                                                                                                            |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| The real Memory's shape differs from `Evidence`   | The adapter maps it; optional fields allow gaps; `capabilities()` covers missing features                           |
| A backend forgets the org filter                    | `org_id` is a required argument, the adapter re-checks every result, and conformance test 1                         |
| The fake is too kind, so M7 looks better than it is | M7's eval runs on lite, not fake                                                                                      |
| Memory Lite becomes permanent by accident           | It lives under `backends/lite/` and is labelled a stand-in; the real Memory has its own plan (`kb-build-plan.md`) |
| The contract PR stalls                              | Start phases 1 to 3 against local copies of the types, then switch to `contracts/` when merged                      |

## 9. Decisions taken (Omer, 2026-12-10) and what is still open

1. Real Memory: **its own service** (A2, section 3b, phase 7).
2. `Evidence` shape in section 3: **approved** by Omer (the team still signs the contract PR).
3. Only reviewers add sources and facts: **yes, for now**.
4. Meeting uses this adapter: **no**, Khazin builds Meeting's own link to Memory; both use the same Memory service API.
5. Write-back: **merge both** (10A approval record + 10B trigger change requests, with fixes). Summary: **both** (decided). Plain code builds the fact sheet; AI adds a short paragraph that the approver reads, edits and confirms before it is stored.
6. Code folder `api/app/memory_adapter/`, Memory Lite under `backends/lite/`: **yes**.
7. Still open: who owns the Memory service itself, and when.

## 10. Extra functionality: write-back (two-way adapter)

Two parts, merged on 2026-12-10 (Omer chose "merge both"): **10A** writes a record when a document is approved; **10B** captures change requests at the moment a person flags, resolves or fills something. Both are extra: none of it is needed for the prototype.

### 10A. Approval-time document record

**Extra, not core.** Nothing in M5, M6 or M7 depends on it, it is built after the prototype (phase 8), and it can be switched off (`MEMORY_WRITEBACK=off`). If it fails, the approval still stands: it runs as its own Job and only retries.

**What it does.** When a document version is **Approved** (M11), the adapter writes to Memory:

1. **A document record:** a pointer and a summary of the document, not the document itself. Later, "we already made a tender response for a managed-services RFP" can be found, and a connector or MCP server can follow the link to fetch everything.
2. **A decision log:** what people decided while building it (a conflict resolved, a gap accepted, a requirement marked not applicable, an input supplied). It records who decided, when, and where, but not the values.
3. **Suggested facts:** statements a reviewer may want to keep as company facts. They wait as *pending* until a reviewer accepts each one through `add_fact`.

```python
class DocumentRecord(BaseModel):  # contracts/evidence.py, kind = "document_record"
    record_id: str
    document_id: str
    version_id: str
    version_number: int
    title: str
    document_type: str
    counterparty_label: str | None  # a name only, never RFP text
    approved_at: datetime
    approved_by: str
    fact_sheet: str  # plain code, always present
    summary: str | None  # AI paragraph confirmed by the approver, ≤ 120 words
    summary_origin: str | None  # "ai_confirmed_by:<user_id>"
    section_titles: list[str]
    coverage: dict[str, int]  # supported / partial / conflict / gap / input counts
    decisions: list[
        DecisionEntry
    ]  # {kind, ref (section key or requirement id), by, at, note ≤ 300 chars}
    link: str  # "quorum://documents/{document_id}/versions/{version_id}" + the web path
    state: Literal["current", "superseded"]  # the next approved version supersedes it
```

**New adapter functions (extra):**

| Function                                                        | Purpose                                                                                                                              |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| `record_document(user, version_id)`                           | Called by a Job (`memory_writeback`) after M11 approves. It refuses anything not Approved. Writing it twice gives the same record. |
| `find_documents(user, query)`                                 | Returns `list[DocumentRecord]` for "have we done this before?" (a screen, and later an MCP tool).                                  |
| `suggested_facts(user, version_id)` / accept via `add_fact` | Pending statements, decided one by one by a reviewer.                                                                                |

Route: `GET /memory/documents?q=`. The backend gets the matching protocol methods and the capability flag `records`. The fake and lite backends store records as a third kind, `document_record`.

### Why this doesn't contradict the other plans or rules

| Rule or plan                                                                                                         | How write-back respects it                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| -------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Records are never evidence** (sector-based retrieval, not last-bid retrieval; no stale-number carry-forward) | `search()`, which M5 and M7 use, never returns `document_record`, and the adapter filters it out again. Records come back only through `find_documents`, so a past bid can never be cited as a source.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| **KB write authority: human-attributed only**                                                                  | It writes only when a person approves, and the record carries `approved_by`. Suggested facts become facts only when a reviewer accepts them (rule 9).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| **Rule 5: drafts are never evidence**                                                                          | Only Approved versions are recorded. Drafts, Submitted and Returned versions are refused.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| **Provenance: nothing from the counterparty's tender**                                                         | The summary and decisions come from the company's own approved document. The RFP is referenced by a name label only, never its text.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| **Rule 4 and non-adaptable fields (prices, dates, quantities)**                                                | Input values are not copied: the decision log says "price_per_seat supplied by X", never the number. The summary is built without numbers, and the M7 number guard is run on it.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| **Rule 1: org isolation**                                                                                      | Records are written and searched within the approver's org only. The conformance suite gains a test for records.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| **Rule 8: logs**                                                                                               | Ids only, as everywhere.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| **Summary text** (decided: **both**)                                                                     | (1) A **fact sheet built in plain code**: title, type, counterparty label, version, approver and date, section titles, coverage counts, decisions. Always accurate. (2) An **AI paragraph** (≤ 120 words) written from the approved sections only, never the RFP, through the shared `llm` wrapper (60 s, 2 retries). It is shown to the approver in the approve dialog to read, edit and confirm. Only the confirmed text is stored, tagged `summary_origin = "ai_confirmed_by:<user>"`. The M7 number guard runs on it: a price, date or quantity must be removed before it can be confirmed. If the model fails or the approver skips it, only the fact sheet is stored and the approval still goes ahead. |
| M5, M6, M7                                                                                                           | Unchanged.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| M11                                                                                                                  | One addition: approval queues the `memory_writeback` Job, and the approve screen lists suggested facts. This was already planned ("promote facts to Memory").                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Meeting                                                                                                              | It can write meeting records the same way later (`kind = "meeting_record"`). Optional.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| Memory module (`kb-build-plan.md`)                                                                                 | Memory must store a third kind, kept out of evidence search. This is small.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |

**Reuse (MIT, credit required):** `mojtaba-py-code/ai-document-assistant` (on Omer's laptop at `C:\work\ai_doc\ai-document-assistant`) has `intelligence/summarize.py::extractive_summary(chunks, style)`: lead sentence per section, skips tables, banners and duplicates, and cites each point. Adapt it as an optional "key points" part of the fact sheet, and keep it as the fallback when the AI paragraph fails. Keep the MIT notice in the copied file and credit it in the PR's "AI use / sources" line and the report.

**Phase 8a (extra, 0.75 d):** `DocumentRecord`, the `memory_writeback` Job hook from M11, `find_documents` and its route, suggested facts, and tests: not Approved is refused, records never appear in `search()`, no numbers appear in summaries, cross-org, and the same record on a second run.

### 10B. Trigger change requests (from ChatGPT's revision, with fixes)

**Idea.** Capture a proposed change to Memory **when it happens**, not only at approval. Each request stays **pending** until a reviewer accepts or rejects it. Document approval and Memory publication are separate: finishing a document never waits for a Memory decision.

| Trigger                                                              | What the user sees                                                                                                             | What is stored                                                                                                                                                                                 |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Flag** a cited passage as wrong or stale (M8 evidence panel) | The cited version; "what is wrong?"; an optional correction or source; a flag with no wording is allowed                       | A pending request pointing at that exact evidence id and version. The published passage stays as it is until a decision.                                                                       |
| **Discrepancy**: M5 marks a claim Conflict                     | Draft and Memory side by side, with three choices: correct the draft, propose a company change, or record a customer exception | Correct the draft: no request. Company change: a pending request (scope `company`). Exception: a pending request (scope `customer:<label>`). The system never picks for the user (rule 9). |
| **Gap answer**: the user types an answer where M7 put a Gap    | The answer is used in this draft at once; "keep this for the company?" with a scope                                            | A pending **addition**, created even if the user skips closeout. **Prices, dates, quantities: never** (see fixes).                                                                 |

**Closeout:** the approve screen lists this document's requests with scope and status. Re-opening or re-approving reuses the same request ids. **No trigger, no write.** Ordinary editing never creates requests.

**Fixes to ChatGPT's version (why each one):**

1. **No prices, dates or quantities in Memory** (rule 4 and the non-adaptable-field rule). A gap answer that the M7 number guard classes as a price, date, quantity or timeline stays only in this document's `data/inputs.json`. It is never proposed, so "customer price reused next time" can't happen.
2. **Keep the approval record (10A)**, which Omer chose; ChatGPT's version had dropped it.
3. **Roles stay simple** (decision 3): any reviewer in the org decides; `scope` is a label (`company`, `customer:<label>`, `document`). Policy owners and delegates are a later Memory-service feature.
4. **Customer exceptions are records, not evidence.** An accepted exception is findable through `find_documents` and the closeout view, but `search()` never returns it, so it can't be cited as company policy.
5. **M4 builds only the adapter side.** The reviewer queue screen, the publication workflow, escalation, reminders and pilot metrics belong to the Memory service plan. For the demo, the fake and lite backends get a minimal queue and decision call.
6. ChatGPT's links to `memory-pdf-docx-v1-plan.md` and `memory-platform-roadmap.md` point to files that don't exist; they are left out.

**Adapter API (extra):**

| Function                                                                                | Behaviour                                                                                                                                                                                |
| --------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `propose_change(user, request: ChangeRequest)`                                        | Validates and stores the request locally with an **idempotency key** (`org + app + event_id`), then sends it through a `memory_propose` Job. Returns `{request_id, status}`. |
| `change_requests(user, document_id=None, status=None)` / `change_request(user, id)` | Closeout view and the reviewer list, org-scoped.                                                                                                                                         |
| `decide_change(user, id, decision)`                                                   | Reviewer only; accept or reject with a reason and the `expected_revision`. If Memory changed since, the request stays pending and the new comparison is shown.                         |

`ChangeRequest {event_id, trigger: flag|discrepancy|gap_answer, action: correct|withdraw|add|exception, scope, target_evidence_id?, target_version?, document_id, version_id, proposed_text?, note?, source_ref?}`. The author is taken from the session. The decision `{actor, at, reason, final_text, published_ref, valid_from, valid_to}` is stored apart from the request.

**Status the user sees:** `waiting to send` (stored locally, Memory unreachable; the Job retries with the same key), then `pending review` (Memory acknowledged it), then `accepted` / `rejected`, or `delivery failed` (after 3 attempts; it can be re-sent by hand).

**Service API additions** (section 3b): `POST /v1/change-requests`, `GET /v1/change-requests`, `GET /v1/change-requests/{id}`, `POST /v1/change-requests/{id}/decision`.

**Rules check:**

- Pending requests are stored apart from evidence and never returned by `search()` (rule 5 spirit, provenance).
- Only a person's accept publishes anything (rule 9).
- Org-scoped everywhere (rule 1).
- Logs carry event and request ids only (rule 8). Draft excerpts in requests are treated as sensitive.
- Prices, dates and quantities never enter Memory (rule 4).
- A manually typed answer with no source is shown to the reviewer as "person-entered, no source".

**Phase 8b (extra, 1.5 d) done when:**

1. A stale flag with no wording creates one pending request on the exact evidence version; a reviewer withdraws it, and it no longer appears in search.
2. Weekend support in a Beta bid against a weekdays policy: all three choices work, and an accepted Beta exception never appears in `search()`.
3. A gap answer of a customer price creates **no** request; a non-numeric gap answer creates exactly one, which survives save, reopen and retries.
4. No trigger: approval makes zero requests.
5. Org B can't list, read or decide org A's requests; an author can't decide.
6. Two reviewers deciding at once: one wins, and the other gets "changed since".
7. Memory down: the request shows "waiting to send", survives a worker restart, and creates one request when Memory returns.

## 11. What happens to work already done

- `feat/m4-memory-lite` keeps its code; phases 2 and 3 move it under `api/app/memory_adapter/backends/`. No work is lost.
- `kb-build-plan.md` becomes the starting plan for the **Memory module**, not M4.
- The M6 plan drops "M4 parses the RFP" (A11).

## Changes during build

- 2026-12-10 · Phase 0: the contract PR (#29, `feat/27-evidence-contract`) carries a copy of this plan, because the Plan check needs the plan file on the PR's own branch. Keep the two copies the same until #29 merges.

## Handoff

_Updated 2026-12-10 by Claude Code, for Codex._
- **Scope this session:** phases 0 to 4 only (Omer). Stop after phase 4; don't start 5 to 8.
- **State:** plan Approved (`3884b90`). Phase 0 done: draft PR #29 adds `contracts/src/quorum_contracts/evidence.py` (`Evidence`, `EvidenceQuery`, `NewFact`) with 7 tests in `contracts/tests/`, waiting on team review (Syed Saad for M7). Phases 1 to 4: not started, no code written on this branch. Old code is still in `api/app/memory/`; its 11 tests pass (`uv run pytest api/tests/memory`).
- **Next steps:** 1) Phase 1: `api/app/memory_adapter/` with `schemas.py` (a local copy of #29's three classes plus `Capabilities`), `errors.py`, `service.py` (adapter API), `backends/base.py`, `__init__.py` re-exporting the API; settings `memory_backend: Literal["fake","lite"] = "fake"` (`USE_FAKES=true` always forces fake) and `memory_search_timeout_seconds = 10`. Tests use a stub backend. 2) Phase 2: move `FakeMemory` to `backends/fake.py` and `seed.py` to `backends/seed.py`; write `api/tests/memory_adapter/test_conformance.py` parametrized over backends (section 5, tests 1 to 8). 3) Phase 3: move `store.py`, `parse.py`, `models.py`, `cli.py` to `backends/lite/`, map to the new `Evidence`, and run the suite on lite (`QdrantClient(":memory:")` + `HashDense`/`HashSparse`). 4) Phase 4: `routes.py`, register in `app/main.py`, Beta-cannot-see-Alpha tests, regenerate `web/lib/api-types.ts`. Then delete `api/app/memory/` and update `docs/context/codemap.md`.
- **Design calls made (not built yet; change them if they don't hold):** (a) `Evidence` has no `org_id`, so the backend protocol returns `(org_id, Evidence)` pairs or a local `BackendEvidence(Evidence)` with `org_id`; the adapter drops other-org items, logs the `evidence_id` only, and strips `org_id`. (b) The adapter also drops kinds the query didn't ask for, `deleted` items from search, and `superseded` ones unless `include_superseded`. (c) Timeout: run the backend call in a small `ThreadPoolExecutor` and wait with `future.result(timeout=...)`, then raise `MemoryUnavailable` → 503 `memory_unavailable` in `app/errors.py`. (d) Page images: lite doesn't keep PDFs today. Save a copy per version at `<memory files dir>/<org hex>/<source_id>-v<n>.pdf` when indexing, and render with PyMuPDF with the bbox drawn. The fake reports `page_images=False`, and the route returns 501. (e) `page.png` checks first that the evidence belongs to the caller's org: 404 before anything else.
- **Watch out for:** route tests use DB orgs with random ids (`alpha`/`beta` fixtures in `api/tests/conftest.py`), but seed evidence uses `ALPHA_ID`/`BETA_ID`. Build the fake from `load_sources()` re-pointed to the fixture org ids, and monkeypatch the adapter's `get_backend`. Smoke test 7 (8 of 10 in the top 3) is unproven on lite with the hash models; if it fails, mark it local-only, never lower the bar. Run `uv run ruff check --fix .` from the repo root before committing (lessons.md). The import rule: only `memory_adapter/backends/` may import `qdrant_client`, `fastembed`, `pymupdf` or `kb` (extend the existing AST test). No DB migrations in phases 0 to 4. Never push to `dev`/`main` or merge; no AI co-author lines.
- **Uncommitted:** nothing.
