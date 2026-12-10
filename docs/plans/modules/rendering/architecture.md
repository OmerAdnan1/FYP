# Architecture: M3 Rendering and export

## 1. Responsibilities

M3 turns **one exact commit of a document** plus **one immutable template version** into a **DOCX or PDF file** that says which version it is, and keeps that file until it is no longer needed.

M3 does **not**: decide states (M2/M11), write document content (M2/M7), create charts (M7), check claims (M5), or talk to Memory (M4). It only reads a commit through M2's `content_of` and `git_store.read_files`.

## 2. Build / reuse / integrate / avoid

| | What |
|---|---|
| **Reuse (built)** | `quarto.render`, `Stamp`, `templates.load/pick/files`, `template_build`, render Job, `render_outputs`, routes, Jobs worker, web export buttons, `quorum` extension |
| **Build** | Runner abstraction (`local`, `docker`); process-tree kill; output validation; cache self-heal + `renderer_version` in the key; duplicate-insert handling; retention in reconcile; evidence appendix filter; section preview (if the spike says yes); `duration_ms` logging; renderer Dockerfile |
| **Integrate** | Quarto 1.11.9 (and its bundled Pandoc/Typst); Docker Engine/Desktop for the `docker` runner; PR #16 (Word watermark) merged first |
| **Avoid** | Gotenberg, LibreOffice, Carbone, docxtpl, WeasyPrint, SaaS PDF APIs, a message broker, object storage, new Python packages, Typst `@preview` packages, mounting the Docker socket into a container |

## 3. Components

```mermaid
flowchart LR
  subgraph Web[web/ Next.js]
    EB[Export buttons]
    PV[Preview pane]
  end
  subgraph API[api/ FastAPI]
    RR[export/routes.py]
    ES[export/service.py<br/>request_render, run_render_job,<br/>cache, validation]
    PS[export/preview.py<br/>NEW, if spike passes]
    VS[versions/service.py<br/>content_of]
    GS[documents/git_store.py]
    TP[export/templates.py]
    JQ[jobs/service.py]
  end
  subgraph Worker[api/app/jobs/worker.py]
    RJ[render handler]
    RN[export/runner.py NEW<br/>LocalRunner / DockerRunner]
  end
  subgraph Engine[Render sandbox]
    Q[quarto render<br/>Pandoc 3.10 + Typst 0.15.1]
    EXT[_extensions/quorum<br/>quorum.lua, stamp.lua,<br/>evidence.lua NEW]
    TPL[_template/ name@vN]
  end
  DB[(PostgreSQL<br/>jobs, render_outputs)]
  FS[(RENDER_DIR<br/>org_id/output_id.ext)]
  REPO[(Bare Git repo<br/>per document)]
  REC[maintenance/reconcile.py<br/>+ render retention NEW]

  EB -- POST /versions/id/render --> RR --> ES
  EB -- GET /jobs/id --> JQ
  EB -- GET /render-outputs/id/file --> RR
  PV -- GET /versions/id/sections/key/preview --> PS
  ES --> VS --> GS --> REPO
  ES --> JQ --> DB
  RJ --> ES
  ES --> TP
  ES --> RN --> Q
  Q --> EXT
  Q --> TPL
  ES --> FS
  ES --> DB
  REC --> DB
  REC --> FS
```

## 4. Data flow: export

```mermaid
sequenceDiagram
  participant W as Web
  participant A as API
  participant DB as PostgreSQL
  participant K as Worker
  participant G as Git store
  participant R as Runner (local or docker)
  participant F as RENDER_DIR

  W->>A: POST /versions/{id}/render?format=pdf
  A->>DB: content_of (org check) + cache lookup by key
  alt cache row exists AND file exists
    A->>DB: insert Job state=succeeded, result {render_output_id, cached:true}
    A-->>W: 202 JobOut (succeeded)
  else cache row exists BUT file missing
    A->>DB: delete stale row, enqueue Job
    A-->>W: 202 JobOut (queued)
  else no cache row
    A->>DB: enqueue Job
    A-->>W: 202 JobOut (queued)
  end
  loop every 2 s
    K->>DB: claim_next (SKIP LOCKED)
  end
  K->>DB: re-check cache (handler is idempotent)
  K->>G: read_files(repo, sha)
  K->>K: load template, check owner, build Stamp
  Note over K: close DB transaction before the long step
  K->>R: render(files, template, extension, stamp, limits)
  R-->>K: bytes or RenderFailed(code)
  K->>K: validate output (magic bytes, zip parts, size)
  K->>F: write .partial then rename
  K->>DB: insert render_outputs (on unique conflict: delete own file, use existing row)
  K->>DB: Job succeeded {render_output_id, cached:false}
  W->>A: GET /jobs/{id} ... then GET /render-outputs/{id}/file
  A->>DB: row by id AND org_id
  A->>F: FileResponse
```

## 5. Processing pipeline inside one render

1. **Collect inputs** (all from the commit, never from the request): `document.qmd`, `sections/*.qmd`, `data/inputs.json`, `assets/*`, `claims/*.json`.
2. **Refuse unsafe paths** (`..`, absolute, backslash, reserved `_extensions/`, `_template/`): built.
3. **Assemble the folder:** files + `_template/` + `_extensions/quorum/` + Quorum's own `_quarto.yml` (execution off; filters `quorum`; stamp block; `evidence: true|false`).
4. **Watermark Word reference doc** if not approved (PR #16).
5. **Run the runner** with the timeout and limits. Kill the **whole process tree** on timeout.
6. **Validate output:** PDF starts with `%PDF-` and contains `%%EOF` near the end; DOCX is a zip with `word/document.xml`; size ≤ `RENDER_MAX_OUTPUT_MB`.
7. **Store and record** (write-then-rename; one row per cache key).

## 6. Lifecycle

```mermaid
stateDiagram-v2
  [*] --> queued: POST render (cache miss)
  [*] --> succeeded: POST render (cache hit, file present)
  queued --> running: worker claims
  running --> succeeded: file stored
  running --> queued: retryable error, attempts < 3 (wait 30 s, then 2 min)
  running --> failed: non-retryable error, or 3rd attempt failed
  running --> queued: worker lost (> 15 min), attempts < 3
  running --> failed: worker lost on 3rd attempt (worker_lost)
  succeeded --> [*]
  failed --> [*]
```

Render output lifecycle (file + row):

```mermaid
stateDiagram-v2
  [*] --> stored: render succeeds
  stored --> served: download
  served --> stored
  stored --> evicted: retention (draft output, not head, older than RENDER_KEEP_DRAFT_DAYS)
  stored --> healed: file missing at lookup -> row deleted, re-render queued
  evicted --> [*]
  healed --> [*]
```

## 7. Error handling and retries

| Code (Job `error_code`) | Cause | Retry? | User message (web `jobErrorMessage`) |
|---|---|---|---|
| `version_not_found` | Version gone or other org | No | The version no longer exists. |
| `template_missing` | Template folder missing | No | The document's template is missing. |
| `template_not_allowed` | Template owned by another org | No | (same) |
| `quarto_missing` | Quarto not found | No | Export is not set up on this server. |
| `runner_unavailable` NEW | Docker runner chosen but Docker not reachable | Yes | Export is waiting for the renderer. |
| `render_timeout` NEW (split from `render_failed`) | Over `RENDER_TIMEOUT_SECONDS` | Yes | The export took too long. |
| `render_failed` | Quarto non-zero exit | Yes | The export could not be rendered. |
| `render_output_invalid` NEW | Output fails validation | No (same input gives same output) | (same as render_failed) |
| `render_too_large` NEW | Output over the size limit | No | The export is too large. |
| `internal_error` | Unexpected exception (type logged only) | Yes | (generic) |

Retries use the existing Jobs policy (max 3 attempts; 30 s, 2 min). No new retry code.

## 8. Caching

- Key: `(org_id, commit_sha, template_ref, format, state, renderer_version)`. **`renderer_version` is new** (F4): a short string computed at worker start from the Quarto version + a hash of `templates/_extensions/quorum/**` + a manual constant in `quarto.py` (bump when render code changes output).
- A hit requires the row **and** the file. Row without file → delete row, render again (F2).
- Concurrent miss → both may render; the second insert conflicts → it deletes its own file and returns the existing row (F5). Acceptable waste at demo volume; no locks added.
- Preview cache (if built): key `(org_id, section_blob_sha, inputs_blob_sha, claims_blob_sha, template_ref, renderer_version)`, stored as files under `RENDER_DIR/{org_id}/preview/`.

## 9. Concurrency

- One worker process, one Job at a time (built). Several workers are safe (`SKIP LOCKED`).
- Temp folders are per render (`tempfile.TemporaryDirectory`), so parallel renders never share files.
- The DB session's transaction is committed/closed **before** the runner starts, so a 3-minute render never holds a pooled connection inside a transaction (matters on Supabase's 5-connection budget).

## 10. Security

| Threat | Control | Status |
|---|---|---|
| Code in a document runs | `execute: enabled: false`, `--no-execute`, format check rejects code cells, Quorum writes `_quarto.yml` | Built |
| Raw Typst/OpenXML/HTML injection | Format check rejects raw blocks; Lua builds Pandoc elements only | Built; evidence filter follows the same rule |
| Read files outside the document | Path checks; Typst root-only; container read-only with only the temp folder mounted | Path checks built; container new |
| Network exfiltration / SSRF | `docker --network none`; templates may not import `@preview` | New |
| Resource exhaustion | timeout + process-tree kill; container memory/CPU/pids limits; output size limit | New |
| Cross-tenant access | `org_id` from session on every query; file path built from DB row | Built |
| Watermark removal by a document | Stamp lives in Quorum's `_quarto.yml`; document can't bring `_extensions/` or `_template/` | Built |
| Preview HTML XSS | Serve with `Content-Security-Policy: default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'`, in an `<iframe sandbox>` with no `allow-scripts` | New (if preview built) |
| Logs leak text | ids, states, codes, durations only | Built pattern |

## 11. Extensibility

- **New company look / document type:** new `templates/<name>/v<N>/` folder. No code.
- **New output format** (e.g. HTML package): add to `FORMATS`, a validator, a media type, and a cache key value. The runner and Job don't change.
- **New runner** (sidecar, remote): implement `Runner.run(folder, args, limits) -> RunResult`.
- **New appendix** (e.g. requirements traceability from M6): another Lua filter reading a file from the commit, switched on in `_quarto.yml`.
