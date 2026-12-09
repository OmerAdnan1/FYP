# Contract: M3 Rendering and export

- **Status:** Draft. Once approved, this replaces `docs/contract.md` section 8 "M3".
- **Labels:** **Built** = exists on `dev` and is tested (unchanged by this plan). **Changed** = built, but this plan changes it. **New** = to build.
- Anything not listed here is unchanged from `docs/contract.md`.

Two developers should be able to build the producer (API/worker) and the consumer (web, M7, M11) from this file alone.

---

## 1. Input contract

### 1.1 HTTP: request an export (Built; behaviour Changed)

`POST /versions/{version_id}/render?format={docx|pdf}`

| Part | Type | Required | Rules |
|---|---|---|---|
| `version_id` (path) | UUID | yes | Must be a version in the caller's organization, else 404 |
| `format` (query) | enum `docx`, `pdf` | yes | Anything else → 422 |
| Session cookie | — | yes | 401 without it. Any role may export any readable version |
| Body | — | no | Ignored. **`org_id`, template, state and SHA are never taken from the request** |

Valid:
```http
POST /versions/5b0c2a7e-6d1f-4c1e-9a43-2f7c1d0e9b11/render?format=pdf
Cookie: quorum_session=…
```
Invalid:
```http
POST /versions/5b0c…/render?format=html          → 422 {"detail": "…format…"}
POST /versions/5b0c…/render                      → 422 (format missing)
POST /versions/<Beta's version>/render?format=pdf → 404 {"detail": "Version not found."}
POST /versions/5b0c…/render?format=pdf  (no cookie) → 401
```

### 1.2 What the render reads (Built; `claims/` New)

All inputs come from the commit the version points at (draft head, or tag `vN`), through `versions.service.content_of` and `git_store.read_files`. Never from the request.

| File in the commit | Used for | If missing |
|---|---|---|
| `document.qmd` | title, section order (include lines), `toc`, `number-sections` | render fails `render_failed` (M2 guarantees it exists) |
| `sections/s-xxxxxxxx.qmd` | content | Quarto include error → `render_failed` |
| `data/inputs.json` | `{{< input key >}}` values | every input shows INPUT NEEDED |
| `assets/img-<hash>.<ext>`, `assets/chart-<hash>.png` | pictures, charts | format check already refused a missing picture |
| `claims/s-xxxxxxxx.json` (contract 4.5) | evidence appendix | no appendix for that section |
| the document's `_quarto.yml` | **ignored**: Quorum writes its own | — |
| `_extensions/**`, `_template/**` | **refused**: `ValueError` → `render_failed` | — |

Server-side inputs (never from the document or request):

| Input | Source |
|---|---|
| Template | `documents.template_ref` → `templates/<name>/v<N>/` (must be usable by the org) |
| Stamp | version state, number, commit SHA |
| Extension | `TEMPLATES_DIR/_extensions/quorum/` |
| Renderer version | computed at worker start (section 4.3) |

### 1.3 Python: the render function (Changed)

```python
from app.export import quarto, runner

result: bytes = quarto.render(
    files,                       # dict[str, bytes]: path in the commit -> bytes
    to="pdf",                    # "docx" | "pdf"
    stamp=quarto.Stamp(state="draft", version="draft v3", sha="<40 hex>"),
    template_files=templates.files(template),
    extensions_dir=settings.templates_dir / "_extensions",
    runner=runner.from_settings(settings),   # NEW: replaces the `quarto=` path argument
    evidence=True,               # NEW: add the evidence appendix when claims files exist
)
```

- Raises `ValueError` for an unknown format or an unsafe path (caller bug).
- Raises `quarto.RenderFailed(code)` where `code` is one of `quarto_missing`, `runner_unavailable`, `render_timeout`, `render_failed`, `render_output_invalid`, `render_too_large`. **New:** the code is an attribute, not parsed from the message. Messages never contain document text.

### 1.4 Runner interface (New)

```python
@dataclass(frozen=True)
class Limits:
    timeout_seconds: int = 180
    memory_mb: int = 1024
    cpus: float = 1.0
    pids: int = 256
    max_output_mb: int = 50

@dataclass(frozen=True)
class RunResult:
    exit_code: int
    timed_out: bool
    duration_ms: int

class Runner(Protocol):
    name: str                      # "local" or "docker"
    def version(self) -> str: ...  # Quarto version string, e.g. "1.11.9"
    def run(self, folder: Path, args: list[str], limits: Limits) -> RunResult: ...
```

| Runner | Behaviour |
|---|---|
| `LocalRunner` | `subprocess.Popen` in a new process group/session; on timeout kills the **whole tree** (POSIX: `os.killpg`; Windows: `taskkill /T /F /PID`). Enforces only time (memory/CPU/pids not enforced locally). Default in dev and CI |
| `DockerRunner` | `docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit {pids} --memory {memory_mb}m --cpus {cpus} --user 1000:1000 --tmpfs /tmp:rw,size=256m -v {folder}:/work:rw -w /work {RENDER_IMAGE} quarto render …`. On timeout: `docker kill` the named container. Never mounts the Docker socket |

### 1.5 Configuration (New settings; defaults shown)

| Env var | Default | Meaning |
|---|---|---|
| `RENDER_RUNNER` | `local` | `local` or `docker` |
| `RENDER_IMAGE` | `quorum-renderer:1.11.9` | Image for `docker`; built from `docker/renderer/Dockerfile` |
| `RENDER_TIMEOUT_SECONDS` | `180` | Whole render, per attempt |
| `RENDER_MEMORY_MB` | `1024` | Docker only |
| `RENDER_CPUS` | `1.0` | Docker only |
| `RENDER_PIDS` | `256` | Docker only |
| `RENDER_MAX_OUTPUT_MB` | `50` | Larger output → `render_too_large` |
| `RENDER_KEEP_DRAFT_DAYS` | `7` | Retention for draft exports that are not the current head |
| `QUARTO_PATH` | auto | Built |
| `PANDOC_PATH` | **Changed:** auto = Quarto's bundled Pandoc first, then PATH only if Quarto isn't installed | The format check must use the renderer's Pandoc |
| `RENDER_DIR`, `TEMPLATES_DIR` | Built | |

Validation at startup: `RENDER_RUNNER` not in {local, docker} → the worker refuses to start. Numbers must be positive.

---

## 2. Output contract

### 2.1 HTTP response to the request (Built)

`202 Accepted`, body `JobOut`:
```json
{
  "id": "0d3c9f62-1a4b-4a63-9f1e-7c3b2c58e0aa",
  "kind": "render",
  "state": "queued",
  "attempts": 0,
  "error_code": null,
  "result": null
}
```
Cache hit (file present): the same shape, already finished:
```json
{
  "id": "6f1e…",
  "kind": "render",
  "state": "succeeded",
  "attempts": 0,
  "error_code": null,
  "result": {"render_output_id": "18141009-d519-4c78-87cb-60151252c9a3", "cached": true}
}
```

### 2.2 Polling `GET /jobs/{id}` (Built; codes extended)

Success:
```json
{"id": "0d3c…", "kind": "render", "state": "succeeded", "attempts": 1, "error_code": null,
 "result": {"render_output_id": "a7e2…", "cached": false}}
```
Waiting to retry (still `queued`, `error_code` says why):
```json
{"id": "0d3c…", "kind": "render", "state": "queued", "attempts": 1,
 "error_code": "render_timeout", "result": null}
```
Final failure:
```json
{"id": "0d3c…", "kind": "render", "state": "failed", "attempts": 1,
 "error_code": "render_output_invalid", "result": null}
```
`result` holds ids only: exactly `{render_output_id: UUID, cached: bool}`. Consumers must ignore unknown extra keys (forward compatibility).

### 2.3 Download `GET /render-outputs/{id}/file` (Built)

| Case | Response |
|---|---|
| Own org, file present | `200`, `Content-Type` `application/pdf` or `application/vnd.openxmlformats-officedocument.wordprocessingml.document`, `Content-Disposition: attachment; filename="<Title>-v<N>-<state>.<ext>"` |
| Other org, unknown id, or file evicted | `404 {"detail": "Export not found."}` |

### 2.4 The file itself (Built; appendix New)

Every export:
- Template look of `documents.template_ref`.
- If state ≠ `approved`: banner at the top and a watermark on every page (`DRAFT, NOT APPROVED`, or `SUPERSEDED`). PDF via Typst page background; Word via the reference-doc header (PR #16).
- Last line: `Version <v2 | draft v3> · <State> · Commit <40-hex sha>`.
- Gaps: `MISSING: <note>`; missing inputs: `INPUT NEEDED: <key>`; supplied inputs: `value unit` with a `Source: …` footnote.
- **New, evidence appendix** (when at least one `claims/*.json` exists and `evidence=True`): a last heading `Evidence` (unnumbered), then per section in document order:
  - the section title;
  - one entry per claim: the sentence, its state in words (`Supported`, `Partial`, `Conflict`, `Gap`), then each source as `<source_title>, <location>: "<quote>"`;
  - an unreadable claims file shows `Evidence for this section could not be read.` (visible, never silent).
  - All text enters as Pandoc `Str`/`Para`/`BulletList` elements (no raw Typst/OpenXML).

Output validation (New) before the file is stored:

| Format | Must hold |
|---|---|
| pdf | starts with `%PDF-`; `%%EOF` within the last 1 KB; size > 0 and ≤ `RENDER_MAX_OUTPUT_MB` |
| docx | valid zip; contains `word/document.xml` and `[Content_Types].xml`; size ≤ limit |

### 2.5 Table `render_outputs` (Changed)

| Column | Type | Notes |
|---|---|---|
| id, org_id, document_id, version_id | UUID | Built |
| commit_sha | varchar(40) | Built |
| template_ref | varchar(100) | Built |
| format | varchar(10) | Built |
| state | varchar(20) | Built |
| size_bytes | int | Built |
| created_at | timestamptz | Built |
| **renderer_version** | varchar(64), not null | New; part of the unique key |
| **duration_ms** | int, not null | New; render time of the attempt that stored it |
| **last_served_at** | timestamptz, null | New; set on download; used by retention |

Unique key: `(org_id, commit_sha, template_ref, format, state, renderer_version)`. Migration `0006_render_outputs_renderer_version` backfills existing rows with `renderer_version = 'legacy'` (they become misses and re-render once).

### 2.6 Logs (Built pattern, extended)

One INFO line per render: `render job=<id> output=<id> format=pdf state=draft cached=false runner=docker duration_ms=1690 size_bytes=61415`. Never titles, section text, file names from the document, Quarto stderr.

---

## 3. Execution contract

| Topic | Contract |
|---|---|
| Sync/async | Always async: POST returns 202 + Job at once. Clients poll `GET /jobs/{id}` (the web app polls; suggested interval 1 s, give up after 5 min) |
| Lifecycle | `queued → running → succeeded | failed`; a retryable failure goes back to `queued` with `error_code` set (architecture section 6) |
| Timeout | `RENDER_TIMEOUT_SECONDS` (180) per attempt, for the whole process tree / container. Stale running Jobs are re-claimed after 15 min (built) |
| Retries | Jobs policy: max 3 attempts, waits 30 s then 2 min. Retryable codes: `render_failed`, `render_timeout`, `runner_unavailable`, `internal_error`. Not retried: `version_not_found`, `template_missing`, `template_not_allowed`, `quarto_missing`, `render_output_invalid`, `render_too_large` |
| Idempotency | Keyed by the cache key. Running the handler twice stores at most one row; a duplicate insert deletes its own file and reuses the existing row. Two POSTs for the same key may create two Jobs; both end with the same `render_output_id` |
| Cache hit | Requires row **and** file. Row without file → row deleted, new Job queued |
| Cancellation | Not supported (renders take seconds). A user who leaves the page simply stops polling; the Job finishes and is cached |
| Resource limits | Docker runner: 1 GB memory, 1 CPU, 256 pids, no network, read-only root, `/tmp` tmpfs 256 MB, non-root user. Local runner: time limit only. Output ≤ 50 MB |
| Transactions | The handler commits/closes its DB transaction before the runner starts and opens a new one to store the result |
| Retention | Nightly reconcile deletes rows+files where: state = `draft` AND commit_sha ≠ the draft's current head AND created_at < now − `RENDER_KEEP_DRAFT_DAYS`. Also deletes rows whose file is missing, and files with no row (older than 1 h). Outputs of submitted, returned, approved and superseded versions are kept |
| Ordering | No ordering guarantee between Jobs |
| Determinism | Same key gives the same visible content. Byte-for-byte equality is **not** promised (PDF/DOCX embed timestamps) |

---

## 4. Integration contract

### 4.1 Public API (stable for the demo)

| Method | Path | Status |
|---|---|---|
| POST | `/versions/{id}/render?format=docx\|pdf` | Built |
| GET | `/jobs/{id}` | Built |
| GET | `/render-outputs/{id}/file` | Built |
| POST | `/versions/{id}/sections/{key}/preview` → 202 Job (`kind=preview`, result `{preview_id, cached}`) | New, **only if spike R3-S1 says build** |
| GET | `/previews/{id}` → 200 `text/html` with CSP header | New, same condition |

Preview contract (if built): renders one section in the document's template look to HTML, inputs and gaps exactly as in export, **no** watermark/banner, no appendix; served with `Content-Security-Policy: default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'` and shown in `<iframe sandbox>` (no `allow-scripts`, no `allow-same-origin`). Cache key `(org_id, section blob sha, inputs blob sha, template_ref, renderer_version)`.

### 4.2 Python API for other modules

| Caller | Uses | Promise |
|---|---|---|
| M7 (writer) | nothing at render time | M7 must commit chart PNGs under `assets/` and `claims/<key>.json` in the contract 4.5 shape; M3 never calls M7 |
| M5 (checker) | nothing | The claims file shape (contract 4.5) is the only coupling. Before M5 exists, tests use hand-written claims files |
| M11 (review) | `export.service.request_render(db, repos_dir, user, version_id, to=…)` | Unchanged signature |
| Reconcile | `export.retention.sweep(db, now) -> SweepReport{rows_deleted, files_deleted, orphans_deleted}` | New; ids and counts only |
| Web | `JobOut`, `jobErrorMessage(code)` | New codes must be added to `web/lib/jobs.ts` in the same PR |

### 4.3 Renderer version

`renderer_version = f"q{quarto_version}-x{ext_hash[:8]}-r{RENDER_CODE_VERSION}"`, e.g. `q1.11.9-x3fa21c0d-r2`.
- `quarto_version` from `runner.version()`.
- `ext_hash` = SHA-256 over the sorted relative paths and bytes of `templates/_extensions/quorum/**`.
- `RENDER_CODE_VERSION` = an int constant in `quarto.py`, bumped by hand when `_project_file()` or the watermark code changes output.
- Template versions are not included: a template ref is immutable by rule.

### 4.4 Versioning and backward compatibility

- HTTP routes are unversioned (single client, one repo). Rules: never remove or rename a field in `JobOut` or `result`; only add. New error codes are additive; the web maps unknown codes to the generic message (it already has a default branch: keep it).
- `render_outputs` changes go through an Alembic migration approved by the whole team (AGENTS.md).
- The claims file shape is owned by contract 4.5 (`contracts/` Claim type). M3's filter must ignore unknown fields and tolerate a missing `evidence` list.
- A Quarto upgrade is a breaking change for cached outputs (handled by `renderer_version`) and must re-run the full render test suite on Windows and CI.
