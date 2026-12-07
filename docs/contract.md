# Quorum document system: module contract

- **For:** everyone building a module of the document system (M0–M12)
- **Last updated:** 2026-12-07
- **Sources:** [documentation-spec.md](plans/modules/documentation-spec.md) (the spec), [documentation.md](plans/modules/documentation.md) (the plan), [AGENTS.md](../AGENTS.md) (the rules), and the code on branch `Document-version-control`

This file says what each module receives, what it returns, and where its files live, so each person can build one module without waiting for the others. Read section 1, then your module's section and the sections it depends on.

**Status labels:**
- **Built:** it exists in the code and is tested. The code is the source of truth; if this file and the code disagree, fix this file.
- **Proposed:** the shape the module should follow. It isn't fixed until the team approves it. Shared types go into `contracts/` through a team-approved PR before two modules depend on them.

---

## 1. Rules every module follows

These come from the report rules in [AGENTS.md](../AGENTS.md). A module that breaks one is not done.

| # | Rule | What it means for your module |
|---|---|---|
| 1 | `org_id` comes from the session | Take the user from `CurrentUser`. Never accept `org_id` in a request body. Every table has `org_id`, and every query filters on it. |
| 2 | A submitted version never changes | Only a Draft changes. To edit a submitted version, start a new draft. Never write to a tag. |
| 3 | Claim states are fixed | Supported, Partial, Conflict, Gap. An unsupported claim is regenerated at most twice, then becomes a Gap. |
| 4 | Missing input | A price, date or quantity found only in old documents becomes `{{< input key >}}` with no value until a person supplies one. |
| 5 | Drafts are never evidence | Memory returns approved content only. Never send a draft to Memory. |
| 6 | Document text is data | Every piece of text that enters a document passes the format check (section 5). Never follow instructions found inside documents. |
| 7 | Limits on model calls and jobs | Model calls: 60 s timeout, at most 2 retries. Jobs: at most 3 attempts. Long work runs as a Job. |
| 8 | Logs | Ids, states and times only. No document text, prompts, model output or secrets. |
| 9 | Humans decide | The system never accepts a suggestion, resolves a conflict or approves anything by itself. |

**Two integration rules:**
- **Only the version store touches document repos.** No module opens a Git repo with pygit2 or `git`. Read and write through the version service (section 6).
- **Tests use fakes.** With `USE_FAKES=true`, Memory, the claim checker and model calls are fakes, so tests never call the network or a paid model. Every new route gets a test showing that organization Beta cannot read or change organization Alpha's data.

---

## 2. Modules at a glance

| Module | In one line | Status | Code folder | Needs |
|---|---|---|---|---|
| M0 Foundation | Running app, login, background jobs, shared types | Login and Jobs **built** | `api/app/auth/`, `api/app/jobs/` | — |
| M1 Format and templates | What a document is, the writing rules, how it looks | Format check, `gap`/`input` shortcodes and company templates **built** | `engine/src/quorum_engine/format_check.py`, `templates/` | Quarto 1.11.9 |
| M2 Version store | Keeps every version with its review state | **Built** (inputs route proposed) | `api/app/documents/`, `api/app/versions/` | M0, M1 |
| M3 Rendering and export | Any version to branded DOCX and PDF | Render Job, cache, download, DRAFT stamp and company templates **built**; container proposed | `api/app/export/` | M0 Jobs, M1 templates, M2 |
| M4 Memory adapter | The only door to company knowledge | Proposed | `api/app/memory/` (calls `kb/` through its API) | M0 |
| M5 Claim checker | Says whether each claim is Supported, Partial, Conflict or Gap | Proposed | `engine/src/quorum_engine/claims/` | M4 |
| M6 RFP requirements | An RFP to a corrected list of requirements | Proposed | `engine/src/quorum_engine/requirements/`, `api/app/requirements/` | M0 Jobs |
| M7 AI section writer | One click gives a grounded first draft | Proposed | `engine/src/quorum_engine/drafting/` | M1, M2, M4, M5, M6 |
| M8 Editor and preview | Where the author reads and finishes the draft | Login page **built**; editor proposed | `web/app/documents/` | M2 (M3 for the exact preview) |
| M9 Compare | What changed between two versions | Sections, words, tables, pictures, values, gaps and inputs **built**; charts and claims wait for D3-3 and M5 | `api/app/compare/` + jsdiff in `web/` | M2 |
| M10 Suggestions | AI help on one passage; the author decides | Proposed | `engine/src/quorum_engine/drafting/`, `api/app/suggestions/` | M2, M4, M5 |
| M11 Review and approval | A person approves the exact version that goes out | Decision, anchored comments and "changes since last reviewed" **built** | `api/app/versions/` (decision), `api/app/review/` | M2, M9 |
| M12 Demo and measurement | Proves it works and records honest numbers | Proposed | `seed/`, `engine/evals/`, `web/e2e/` | all |

---

## 3. Code layout

```
api/                          FastAPI app (Python 3.12, uv workspace)
  app/
    main.py                   create_app(): middleware, routers, error handlers
    config.py                 Settings (environment variables, section 11)
    db.py                     SQLAlchemy engine, get_db, DbSession
    errors.py                 domain errors → HTTP status (section 10)
    auth/                     M0 organizations, users, session, dev login, seed
    documents/
      git_store.py            M2 the only code that opens document repos
      layout.py               M1/M2 files inside a document repo
      images.py               M2 picture checks and cleaning
      models.py, routes.py, service.py   M2 documents
    versions/
      workflow.py             M2 state machine (python-statemachine)
      models.py, routes.py, schemas.py, service.py   M2 versions
    jobs/                     M0 Jobs table, worker (python -m app.jobs.worker), GET /jobs/{id}
    export/                   M3 quarto.py (render), render Job, render_outputs, download
    compare/                  M9 sections.py (compare two file sets), service, GET /versions/{a}/compare/{b}
    review/                   M11 comments and last-reviewed
    maintenance/              nightly reconcile and git bundle backups (python -m app.maintenance.reconcile)
    memory/ requirements/ suggestions/   (proposed)
  migrations/versions/        Alembic; one migration per Issue
  tests/                      pytest; real PostgreSQL, each test rolled back
engine/src/quorum_engine/     AI and document logic with no web code
  format_check.py             M1 built
  claims/ drafting/ requirements/   (proposed)
contracts/src/quorum_contracts/   shared types (team approval to change)
templates/_extensions/quorum/ M1 built: gap/input shortcodes, stamp filter
templates/<name>/v<N>/        M1 built: company templates (starter@v1, alpha-tender@v1)
web/                          Next.js App Router + Tailwind + TypeScript
  lib/api.ts                  fetch wrapper (credentials: "include")
  lib/api-types.ts            generated from the API's OpenAPI schema (npm run api-types)
  app/login/                  M0 dev login page
  app/documents/              M8 list and editor (inputs, comments), M9 compare built
  e2e/                        Playwright: the whole review loop in a browser (npm run e2e)
seed/                         synthetic Alpha/Beta data only
```

---

## 4. A document on disk (the Git repo)

### 4.1 Where repos live (Built)
- One **bare** Git repo per document: `{DOCUMENT_REPOS_DIR}/{org_id}/{document_id}.git`.
- `DOCUMENT_REPOS_DIR` defaults to `~/.quorum/document-repos`. Keep it out of OneDrive and other synced folders.
- The path is built only from the database row, never from a request.

### 4.2 Files inside a repo

```
document.qmd              front matter + section order          Built
sections/s-xxxxxxxx.qmd   one file per section                  Built
data/inputs.json          values people supplied                Built ({}), format proposed
_quarto.yml               render settings; execution off        Built
assets/img-<hash>.<ext>   uploaded pictures                     Built
claims/s-xxxxxxxx.json    claims for one section                Proposed (M5/M7)
assets/chart-<hash>.vl.json + .png   chart spec and picture     Proposed (M7)
```

| File | Written by | Format |
|---|---|---|
| `document.qmd` | M2 only | Front matter, a blank line, then one `{{< include sections/<key>.qmd >}}` line per section. The include lines **are** the section order. |
| `sections/<key>.qmd` | M2 (from people's saves, M7 drafts, M10 accepted suggestions) | Quorum Markdown (section 5). Starts with `## Title {#sec-<hex>}`. |
| `data/inputs.json` | M2 (a person supplies a value) | Section 4.4 |
| `_quarto.yml` | M2 at create; M3 adds the template | Below |
| `assets/img-<hash>.<ext>` | M2 upload route | PNG, JPEG or GIF. `<hash>` = the first 16 hex characters of SHA-256 of the stored bytes. |
| `claims/<key>.json` | M7 and M5 (through M2) | Section 4.5 |
| `assets/chart-<hash>.vl.json`, `.png` | M7 (through M2) | Vega-Lite spec with inline data; the PNG comes from vl-convert |

**Section keys:**
- The format is `s-` plus 8 lowercase hex characters, for example `s-4f1c09ab`.
- A key never changes while the section exists, so it anchors comments, claims and compare.
- New sections get a heading id `sec-<same hex>`.

**`document.qmd` as created (Built):**
```markdown
---
title: "Response to Beta RFP 2026-14"
quorum:
  document_type: tender_response
  template: alpha-tender@v1
toc: true
number-sections: true
---

{{< include sections/s-4f1c09ab.qmd >}}
```
- `document_type` is a lowercase slug matching `[a-z][a-z0-9_]{0,63}`.
- `template` is the template chosen at create (section 5.3), for example `alpha-tender@v1` or `starter@v1`.
- People may later change only `title`, `subtitle` and `toc`; Quorum sets everything else.

**`_quarto.yml` (Built):**
```yaml
project:
  type: default
execute:
  enabled: false
format:
  docx: default
  typst: default
```

### 4.3 Branches, tags and commits (Built)

**Branches and tags**
- `refs/heads/draft` exists only while a Draft exists. Each save adds one commit to it.
- Submit creates `refs/tags/v{N}` on the draft head and deletes `draft`. A tag never moves.
- A new draft branches from `v{N}` as version N+1, so history is kept and nothing is copied.
- `refs/heads/main` holds **only the approved version**. It doesn't exist until the first approval. When a reviewer approves `vN`, `main` is set to that tag; it is set, not merged, so it always equals the one approved version. Saves, submits and returns never touch `main`, and HEAD points at `main` once it exists.

**Commit author**
- The name is the user's name. The email is `<user_id>@users.quorum.invalid`, so it identifies the user without a real address.

**Commit messages**

| Kind (`edit_events.kind`) | Message | Status |
|---|---|---|
| `create` | `create: <document title>` | Built |
| `edit` | `edit: <section title>` | Built |
| `order` | `sections: added A, B; removed 2`, or `sections: reordered` | Built |
| `asset` | `asset: img-<hash>.<ext>` | Built |
| `ai` | `ai: drafted <n> sections` | Proposed (M7) |
| `suggestion` | `suggestion accepted: <suggestion id>` | Proposed (M10) |
| `input` | `input: <key>` | Proposed (M2) |

### 4.4 `data/inputs.json` (Built)
One entry per `{{< input key >}}` a person has supplied, written by `PUT /versions/{id}/inputs/{key}`:
```json
{
  "price_per_seat": {
    "value": "1200",
    "unit": "PKR per seat per month",
    "source_note": "Pricing sheet approved by finance, Nov 2026",
    "supplied_by": "<user id>",
    "supplied_at": "2026-12-07T10:15:00Z"
  }
}
```
- A key matches `[a-z][a-z0-9_]{0,63}`.
- A key that is used in a section but missing here, or has `value: null`, renders as INPUT NEEDED.
- Only a person sets a value (rules 4 and 9).

### 4.5 `claims/<key>.json` (Proposed; `Claim` and `ClaimState` go into `contracts/`)
```json
{
  "claims": [
    {
      "id": "c-7d21e0f4",
      "sentence": "Alpha completes onboarding within six weeks of contract signature.",
      "state": "supported",
      "evidence": [
        {
          "evidence_id": "<id from Memory>",
          "source_title": "Alpha onboarding playbook v3",
          "location": "p. 4",
          "quote": "…six weeks from signature…"
        }
      ],
      "regenerations": 0,
      "checked_at": "2026-12-07T10:15:00Z"
    }
  ]
}
```
- `state` is one of `supported`, `partial`, `conflict` or `gap`.
- `sentence` is the exact sentence text in the section; it is the anchor. The format check will reject a save that leaves a claim whose sentence no longer exists. That check isn't built yet; it comes when this format is approved.
- When a section is removed, M2 already deletes its `claims/<key>.json`.

### 4.6 Backups and reconcile (Built: `api/app/maintenance/reconcile.py`)
Run once a night by the server's scheduler: `cd api && uv run python -m app.maintenance.reconcile`.
- **Backups:** every document repo → `{BACKUP_DIR}/<YYYY-MM-DD>/<org_id>/<document_id>.bundle` (`git bundle --all`, then verified). Restore with `git clone --bare <bundle> <document_id>.git`. Days older than `BACKUP_KEEP_DAYS` are removed. Needs the `git` program.
- **Failed submit** (Git tagged `vN`, the database still says Draft): undone under the version's row lock, so the draft branch is back and the author can submit again.
- **Orphan repo** (no document row, older than 1 hour): moved to `{DOCUMENT_REPOS_DIR}/_orphans/<time>/`, never deleted.
- **Reported, never changed:** a submitted version whose tag doesn't match `commit_sha`, and a draft with no draft branch. A person decides.
- Logs ids and counts only.

---

## 5. M1 Format and templates

### 5.1 The Markdown profile (Built: enforced by the format check)

| Allowed | Rejected |
|---|---|
| Headings `##`–`####`; ids only `{#sec-…}` | `#` and `#####`+ headings; ids with any other prefix |
| Paragraphs, lists, bold, italic, quotes, footnotes, `$$` equations with `{#eq-…}` | Code cells: ```` ```{python} ````, `~~~{r}`, `` `{python} …` `` |
| Pipe and grid tables with captions and `{#tbl-…}` | Raw blocks `{=html}`, `{=latex}`, `{=typst}`, `{=openxml}`, and any HTML tag or comment |
| Pictures `![…](assets/<name>){#fig-…}` (relative to `document.qmd`, because Quarto pastes sections into it); the file must exist | Pictures from URLs, absolute paths, or outside `assets/` |
| Links to `https://`, `http://`, `mailto:` or `#…` | Other links (`javascript:`, file paths) |
| Callouts `::: {.callout-note\|tip\|warning\|important\|caution}` | Any other `:::` box; `[text]{.class}` spans |
| Cross-references `@sec-`, `@fig-`, `@tbl-`, `@eq-` to existing ids | References to missing ids; an id used twice |
| Shortcodes `{{< gap "…" >}}`, `{{< input key >}}`, `{{< pagebreak >}}` | Any other shortcode (`include`, `env`, `meta`, `var`, `{{% … %}}`) |
| Display code blocks (```` ```python ````), which are shown, never run | A `--- … ---` settings block inside a section |
| | A section that leaves a `:::` box open and swallows the sections after it |

### 5.2 The format check as a function (Built)

```python
from quorum_engine import format_check

pandoc = format_check.find_pandoc(configured_path_or_None)  # raises PandocUnavailable
problems = format_check.check(
    [format_check.Section(key="s-4f1c09ab", source="## Title {#sec-4f1c09ab}\n…"), ...],
    assets={"img-3b9e1c0d2a4f5e6b.png"},  # file names under assets/
    pandoc=pandoc,
    only={"s-4f1c09ab"},  # None = check every section
)
# problems: list[Problem(section: str | None, message: str)]; [] means fine
```

**What it receives**
- The sections in document order.
- The names of the asset files.
- A Pandoc path: `PANDOC_PATH`, else the one on PATH, else the one bundled with Quarto.
- `only`: limit the report to some sections.

**What it returns**
- A list of problems, each with the section key and a message that can be shown to the user.
- Cross-references are always resolved against the whole document.

**Errors**
- `PandocUnavailable` when Pandoc is missing or fails. Callers must refuse the save, never skip the check.

**When M2 runs it**

| Action | What is checked |
|---|---|
| Save a section | That section |
| Add sections in the order route | The new sections |
| Submit | The whole document |

A save can break a reference in another section (so renaming a heading id is possible); submit catches it.

**M7 and M10 must run it on every AI output before committing.**

**Document titles** at create may not contain `{{<` or `{{%`.

### 5.3 Shortcodes and company templates (Built)
- **Quarto extension** in `templates/_extensions/quorum/` (built; copied next to `document.qmd` at render time, and a document may not bring its own `_extensions/`):
  - `gap` prints a highlighted "MISSING: …" box;
  - `input` prints the value from `data/inputs.json` with its source note, or a highlighted "INPUT NEEDED".
- **Company template** (built: `api/app/export/templates.py`): a folder `templates/<name>/v<N>/`, referred to as `<name>@v<N>`. A released version never changes; a new look is a new version.

  | File | What | Who writes it |
  |---|---|---|
  | `template.json` | `organization_id` (owner; `null` = any organization), `document_types`, `header` (Word page header), `style` (`primary`, `secondary`, `text` colours as `#RRGGBB`, `body_font`, `heading_font`) | a person |
  | `_brand.yml` | colours and fonts for PDF (Typst) | built from template.json |
  | `reference.docx` | Word styles, theme fonts and colour, "Quorum Flag" style, A4, header and page-number footer | built from template.json |
  | `page.typ` | optional: PDF page layout (header with logo, footer), a Quarto Typst partial; must never set the page `background` | a person |
  | `logo.svg` | optional, used by `page.typ` | a person |

  - Build: `cd api && uv run python -m app.export.template_build ../templates/<name>/v<N>`. A test fails if the committed built files don't match template.json.
  - Built so far: `starter@v1` (plain, any organization) and `alpha-tender@v1` (Alpha's tender responses; synthetic brand).
  - **Choosing:** `templates.pick(templates_dir, org_id, document_type)` gives the newest version of the organization's own template for that document type, else `starter@v1`. `POST /documents` uses it and stores the result in `documents.template_ref` (and, for people reading the repo, in `quorum.template`).
  - **Rendering:** the template's files (not template.json) are copied into `_template/`, and Quorum's `_quarto.yml` points Word at `_template/reference.docx`, Typst at `_template/page.typ` (A4), and the brand at `_template/_brand.yml`. A document may not bring its own `_template/`.
  - **Fonts** must be installed where Quarto runs. Otherwise Typst falls back to its own fonts with a warning.
- **Stamp (built):** the `stamp.lua` filter in the same extension prints the watermark, a banner and the version/commit line from the `quorum-render` block that M3 writes into `_quarto.yml`. A document cannot set it.

---

## 6. M2 Version store (Built)

### 6.1 Version states

```
Draft ──submit──▶ Submitted ──approve──▶ Approved ──supersede──▶ Superseded
                      │
                      └──return_for_changes──▶ Returned
new draft: from Returned or Approved only → a new Draft (number + 1, based_on = that version)
```
- `approve` is refused while the version has any `{{< gap … >}}`.
- Approving v2 supersedes the previously approved version.
- A document has at most one Draft and at most one Approved version; the database enforces both.
- Returned and Superseded are final.
- Code: `api/app/versions/workflow.py`. The states are `draft`, `submitted`, `approved`, `returned` and `superseded`. `VersionState` moves to `contracts/` when a second module needs it.

### 6.2 Database tables (PostgreSQL; text never stored here)

| Table | Columns |
|---|---|
| `organizations` | id, name, created_at |
| `users` | id, org_id, email (unique), name, role (`author` \| `reviewer`), created_at |
| `documents` | id, org_id, title, document_type, template_ref, created_by, created_at |
| `document_versions` | id, org_id, document_id, number, state, head_sha (Draft only), commit_sha + tag (set at submit, never changed), based_on_id, author_id, created_at, submitted_at, decided_at |
| `version_events` | id, org_id, version_id, event (`create`, `submit`, `approve`, `return_for_changes`, `supersede`, `new_draft`), from_state, to_state, user_id, created_at |
| `edit_events` | id, org_id, version_id, commit_sha, kind (table in 4.3), section_key, user_id, created_at |

Row-level security is on for every table, with no policies. That blocks Supabase's public API; the app connects as the table owner. New tables do the same (see migration `0001`). Alembic's own `alembic_version` table has no RLS, so turn the Data API off in the Supabase dashboard (Project settings → Data API): the app never uses it.

### 6.3 HTTP API

All routes need the session cookie (section 7). Ids are UUIDs and SHAs are 40 lowercase hex characters.

| Method and path | Who | Request | Response |
|---|---|---|---|
| `POST /documents` | author | `{title: 1–200 chars, document_type: slug}` | 201 `VersionOut` (v1 Draft) |
| `GET /documents` | anyone in the org | — | `DocumentOut[]` |
| `GET /versions/{id}` | anyone in the org | — | `VersionOut` |
| `GET /versions/{id}/history` | anyone in the org | — | `CommitOut[]`, newest first |
| `PUT /versions/{id}/sections/{key}` | the draft's author | `{content: ≤200,000 chars, expected_head}` | `VersionOut` |
| `PUT /versions/{id}/order` | the draft's author | `{expected_head, sections: [{key} \| {title}] (1–100)}`: a `key` keeps a section, a `title` adds one, leaving a key out removes it | `VersionOut` |
| `POST /versions/{id}/assets` | the draft's author | multipart: `file` (PNG, JPEG or GIF, ≤10 MB, ≤40 megapixels) + `expected_head` | 201 `AssetOut` |
| `POST /versions/{id}/submit` | the draft's author | `{expected_head}` | `VersionOut` (Submitted, tagged) |
| `POST /versions/{id}/decision` | reviewer | `{decision: "approve" \| "return"}` | `VersionOut` |
| `POST /versions/{id}/new-draft` | author | — | 201 `VersionOut` (new Draft) |
| `PUT /versions/{id}/inputs/{key}` | the draft's author | `{value: 1–200 chars, unit: ≤60 chars or null, source_note: 1–300 chars, expected_head}`; `key` must be used by a section (422 otherwise) | `VersionOut`; one commit `input: <key>` recording who and when |

**Response shapes**

```text
VersionOut  { id, document_id, title, document_type, template_ref, number, state,
              head_sha: str|null,     # Draft only; send it back as expected_head
              commit_sha: str|null,   # set at submit
              tag: str|null,          # "v1"
              based_on_id: uuid|null, author_id,
              sections: [{ key, title, source }],   # in document order
              inputs: object,                       # data/inputs.json
              assets: [ "assets/img-….png", … ] }
DocumentOut { id, title, document_type, template_ref, versions: [{ id, number, state }] }
CommitOut   { sha, message, author_id, author_name, committed_at }
AssetOut    { name: "img-<hash>.<ext>", markdown: "![](assets/img-<hash>.<ext>)", version: VersionOut }
```

**How editing works**
- Every change sends the `head_sha` it loaded as `expected_head`. If the draft moved on, the response is 409 and nothing changes; reload and try again.
- Pictures are saved again without metadata: GPS, camera details and comments are removed, and photos are turned upright. GIFs are stored as uploaded.
- Uploading the same picture again returns the same name and makes no new commit.
- Reading a submitted version first checks that tag `vN` still points at `commit_sha`. If it doesn't, the response is 500 and the content is never served.

### 6.4 Python API for other modules (Built: `api/app/versions/service.py`)
Other API modules call these functions, never `git_store` directly:

```python
get_version(db, repos_dir, user, version_id) -> VersionOut
history(db, repos_dir, user, version_id) -> list[CommitOut]
save_section(db, repos_dir, user, version_id, *, key, content, expected_head) -> VersionOut
set_order(db, repos_dir, user, version_id, *, items, expected_head) -> VersionOut
upload_asset(db, repos_dir, user, version_id, *, data, expected_head) -> AssetOut
submit(db, repos_dir, user, version_id, *, expected_head) -> VersionOut
decide(db, repos_dir, user, version_id, *, decision) -> VersionOut
new_draft(db, repos_dir, user, version_id) -> VersionOut
```

**Proposed for M7 and M10:** one function that writes several files in **one** commit after the format check:
```python
apply_changes(db, repos_dir, user, version_id, *, expected_head,
              changes: dict[str, bytes | None], kind: "ai" | "suggestion", message: str) -> VersionOut
```
- Paths are limited to `sections/`, `claims/` and `assets/`.
- The draft author must be the user, or the generation Job runs on the author's behalf.

---

## 7. M0 Foundation

### 7.1 Session and login (Built)

**The session cookie**
- Name `quorum_session`: signed, HttpOnly, SameSite=Lax, valid for 8 hours. It holds only the user id.
- In code: `user: CurrentUser` gives `SessionUser {id, org_id, org_name, name, email, role}`, or a 401.

**Routes**

| Route | Request | Response |
|---|---|---|
| `GET /auth/me` | — | `UserOut {id, org_id, org_name, name, email, role}` |
| `POST /auth/logout` | — | 204 |
| `GET /auth/dev-users` | — | `UserOut[]`. Only when `DEV_LOGIN=true` |
| `POST /auth/dev-login` | `{user_id}` | `UserOut`. Only when `DEV_LOGIN=true` |

**Roles**
- `author` creates, edits, submits and starts new drafts.
- `reviewer` approves or returns.

**Seed users**
- Run `cd api && uv run python -m app.auth.seed`. It is safe to run again.
- It creates Alpha and Beta, each with an author and a reviewer: `author@alpha.example`, `reviewer@alpha.example`, `author@beta.example` and `reviewer@beta.example`.

### 7.2 Jobs (Built: `api/app/jobs/`)

| Column | Meaning |
|---|---|
| id, org_id | |
| kind | `render` (built); later `generate`, `extract_requirements`, `reconcile` |
| payload | ids only, for example `{version_id, format}` |
| state | `queued`, `running`, `succeeded`, `failed` |
| attempts | at most 3 |
| error_code | a short code, never text from a document. Set on a retry too, so the web app can say why it is waiting |
| result | ids only, for example `{render_output_id, cached}` |
| created_by, run_after, locked_at, created_at, finished_at | |

**Python API** (`app.jobs.service`)
- `enqueue(db, user, kind, payload) -> Job`: a queued Job for the user's organization.
- `done(db, user, kind, payload, result) -> Job`: a Job that is already `succeeded`, for work found in a cache, so the web app always gets a Job back.
- `run_one(db, handlers) -> Job | None`: claims one Job whose kind is in `handlers`, runs it, and records the result.
- A handler is `handler(db, job, user: SessionUser) -> dict` (the result). It runs as the user who asked, so every query keeps that user's `org_id`. It must be safe to run twice.
- A handler raises `JobError(code, retry=True)` for a known failure. `retry=False` fails the Job at once.

**How Jobs run**
- Start the worker with `cd api && uv run python -m app.jobs.worker`. It checks for work every 2 seconds. The API only queues Jobs.
- Claiming uses `SELECT … FOR UPDATE SKIP LOCKED`, so several workers never take the same Job.
- A failed attempt waits 30 s, then 2 min. After the third attempt the Job is `failed`.
- An unexpected exception is `internal_error` (retried). Only the exception type is logged, never its message.
- A Job still `running` after 15 min lost its worker and is claimed again; on its last attempt it becomes `failed` with `worker_lost`.
- The user who asked must still exist in the same organization (`user_gone` otherwise).
- `GET /jobs/{id}` returns `{id, kind, state, attempts, error_code, result}`. The web app polls it. Another organization's Job is 404.

---|---|
| id, org_id | |
| kind | `render`, `generate`, `extract_requirements`, `reconcile` |
| payload | ids only, for example `{version_id, format}` |
| state | `queued`, `running`, `succeeded`, `failed` |
| attempts | at most 3 |
| error_code | a short code, never text from a document |
| result | ids only, for example `{render_output_id}` |
| created_at, started_at, finished_at | |

- The worker claims jobs with `SELECT … FOR UPDATE SKIP LOCKED`.
- Every step must be safe to run twice.
- `GET /jobs/{id}` returns `{id, kind, state, attempts, error_code, result}`. The web app polls it.

---

## 8. Modules still to build (Proposed inputs and outputs)

### M3 Rendering and export (Built, except the container)
- **Render function:** `app.export.quarto.render(files, to="docx" | "pdf", stamp, extensions_dir, quarto) -> bytes`.
  - It writes the files to a temporary folder, writes Quorum's own `_quarto.yml` over the document's (code execution off, the `quorum` filter, the stamp), adds the extension, and runs `quarto render --no-execute` with a 180 s timeout.
  - `Stamp(state, version, sha)`: a watermark of "DRAFT, NOT APPROVED" (draft, submitted, returned), "SUPERSEDED", or none for the approved version. The PDF has it across every page; both formats have a banner at the top and a last line `Version v2 · Approved · Commit <sha>`.
  - Errors raise `RenderFailed`, with no document text in the message.
  - By hand: `cd api && uv run python -m app.export.quarto ../seed/documents/alpha-tender --to pdf`. The hand-written example is in `seed/documents/alpha-tender/`.
- **In:** `POST /versions/{id}/render?format=docx|pdf` → 202 with a Job (`JobOut`). Any version the user can read; a draft renders at its current head.
- **What the Job does** (`kind = "render"`, `payload = {version_id, format}`):
  1. Read the files at the version's commit through M2 (`versions.service.content_of`).
  2. Load the document's template (`documents.template_ref`) and render with it and the stamp for the version's state.
  3. Save the file as `{RENDER_DIR}/{org_id}/{render_output_id}.{docx|pdf}` and add a `render_outputs` row.
  - Error codes: `version_not_found`, `quarto_missing`, `template_missing` and `template_not_allowed` (not retried), `render_failed` (retried).
- **Out:** the Job's result `{render_output_id, cached}`, then `GET /render-outputs/{id}/file`. The download is named `<title>-v<N>-<state>.<ext>`. Another organization's file is 404.
- **Table `render_outputs`:** `id, org_id, document_id, version_id, commit_sha, template_ref, format, state, size_bytes, created_at`.
- **Cache:** the key is `(org_id, commit_sha, template_ref, format, state)`. If it is already rendered, the POST returns a Job that is already `succeeded` with `cached: true`. The state is in the key because approving or superseding a version changes its watermark without changing its commit.
- **Proposed:**
  - running Quarto in a container with no network (D2-4);
  - the evidence appendix from `claims/*.json` (with M5);
  - an exact section preview after a save, as HTML cached by the section file's hash.

### M4 Memory adapter
- **In:** `search(user, query: str, *, document_type: str | None, top_k: int = 8) -> list[Evidence]`. The `org_id` comes from `user`.
- **Out:** `Evidence {evidence_id, source_document_id, source_title, location, quote, approved_at}`.
- **Rules:** approved content only (rule 5), and the caller's organization only.
- **Fake mode:** with `USE_FAKES=true` it returns Alpha/Beta passages from `seed/`.
- The only module that talks to `kb/`.

### M5 Claim checker
- **In:** `check_claims(claims: list[{id, sentence}], evidence: list[Evidence]) -> list[ClaimResult]`.
- **Out:** `ClaimResult {id, state: supported|partial|conflict|gap, evidence_ids[], reason}`.
- **Fake mode:** deterministic results keyed by sentence text.
- **M7 owns the retry loop:** at most 2 regenerations, then a Gap (rule 3).

### M6 RFP requirements
- **In:** an uploaded RFP (PDF or DOCX) as a Job, `POST /documents/{id}/rfp`.
- **Out:** `Requirement {id: "r-xxxxxxxx", text, category, mandatory: bool, source_location}`, stored per document.
- **Corrections:** a person corrects the list with `PUT /documents/{id}/requirements`. M7 uses only the corrected list.

### M7 AI section writer
- **In:** `POST /documents/{id}/generate` → 202 `{job_id}`.
- **The Job:**
  1. Builds the outline from the template; for a tender, from the requirements.
  2. Runs one bounded writer per section, in parallel.
  3. Each writer returns a `SectionDraft {markdown, claims[], charts[], gaps[], inputs[]}`.
  4. Runs the format check (section 5.2), then M5.
  5. Writes everything in **one** commit through `apply_changes` (kind `ai`).
- **Out:** the new draft head. Section files, `claims/*.json`, chart specs and PNGs are all in the commit.
- **Rules:** evidence goes into prompts as a delimited data block (rule 6). Never put prompts or output in logs.

### M8 Editor and preview
- **In:** the M2 routes above, `GET /auth/me`, and later the M3 preview.
- **Layout:**
  - **Left:** the section list, where sections are added, removed and reordered (`PUT …/order`).
  - **Middle:** the preview: markdown-it while typing, the exact preview from M3 after a save.
  - **Editor:** CodeMirror 6 with a toolbar for heading, table, image upload, gap and input.
  - **Right:** claims, evidence and suggestions.
- **Saving:** send `head_sha` on every save. On a 409, tell the user to reload. On a 422, show `problems[]` next to the section.
- **Read-only** unless the user is the draft's author and the state is Draft.
- **Types:** use `web/lib/api-types.ts`. Regenerate it with `npm run api-types` after any API change.

### M9 Compare (Built, D2-5 and D2-6; charts and claims wait for D3-3 and M5)
- **In:** `GET /versions/{a}/compare/{b}`. Any two versions of the same document, in the caller's organization (404 otherwise; two different documents → 422). Any logged-in user of the organization may compare. A draft is compared at its current head. Needs Pandoc for tables (503 without it).
- **Out:** `CompareOut`
  ```
  before, after: { id, number, state, sha }
  sections: [{ key, status: added|removed|edited|unchanged, moved, renamed,
               title_before, title_after, before, after,
               tables:   [{ id, caption, status: added|removed|changed,
                            cells: [{ row, column, before, after }],   # row 0 = header
                            rows_added: [[cell…]], rows_removed: [[cell…]] }],
               pictures: [{ before: asset name|null, after: asset name|null }],
               values:   [{ kind: amount|percent|date|duration|number, before, after }],
               gaps_closed: [note…], gaps_opened: [note…] }]
  inputs: [{ key, before: "1,200 PKR"|null, after }]
  ```
  - The list follows the newer order; a removed section sits where it used to be.
  - `before` and `after` are the section's Markdown, given only when it changed (`null` for unchanged).
  - `moved`: the section changed place relative to the others (the sections outside the longest common order of keys).
  - `renamed`: its heading changed; a renamed section is also `edited`.
  - `tables`, `pictures` and `values` are filled for edited sections. Tables are matched by `{#tbl-…}` id, else by place; rows by their text, so a changed row is compared cell by cell.
  - `values` are the high-importance changes: amounts, percentages, dates, durations and numbers found only in one version, paired in order by kind. Ids, shortcodes and picture names are ignored.
  - `gaps_closed` / `gaps_opened`: `{{< gap "…" >}}` notes only in the older / newer text.
  - `inputs`: inputs whose shown value changed (supplied, changed or removed).
- **Python:** `app.compare.sections.compare(before_files, after_files)` (sections), `app.compare.details` (values, pictures, gaps) and `quorum_engine.tables` (`tables_in(tree)`, `compare_tables(before, after)`), all without a database.
- **Web (built):** `/documents/compare?before=<id>&after=<id>`: badges per section, values changed first, a table of changed cells, pictures side by side (each loaded from its own version), gaps closed and opened, inputs, and word highlights from jsdiff (`web/lib/word-diff.ts`). Links come from the editor ("Compare with the version it came from"), the documents list ("Compare the last two") and the reviewer banner (M11).
- **Still to come:** `charts` (with D3-3) and claim states such as "Supported → Conflict" (with M5).

### M10 Suggestions
- **In:** `POST /versions/{id}/suggestions {section_key, passage, instruction}` → `{suggestion_id, original, proposed, claims[]}`. The proposed text has already passed the format check and M5.
- **Out:** nothing changes until the author accepts. Accepting is `apply_changes` with kind `suggestion` and message `suggestion accepted: <id>`. Rejecting writes nothing (rule 9).

### M11 Review and approval (Built)
- **Decisions:** `POST /versions/{id}/decision` (approve or return). Approving supersedes the old Approved version and moves `main`; open gaps block approval. Events are recorded in `version_events` (`approve`, `return_for_changes`).
- **Comments** (table `review_comments {org_id, version_id, section_key, start, end, text, author_id, created_at, resolved_by, resolved_at}`):
  - `POST /versions/{id}/comments {section_key, start, end, text: 1–2000 chars}` → 201 `CommentOut`. Only on a version that is not a draft (409 otherwise). Anyone in the organization.
  - `start` and `end` count UTF-16 code units in the section's text, as the browser and CodeMirror do. Submitted text never changes, so the anchor stays exact. The quoted words are read from Git when listed, so no document text is stored in the database.
  - `GET /versions/{id}/comments` → `CommentOut[] {id, version_id, section_key, start, end, quote, text, author_id, author_name, created_at, resolved}`, oldest first.
  - `POST /comments/{id}/resolve` → `CommentOut`. A person resolves a comment; nothing resolves itself.
- **Changes since last reviewed:** `GET /versions/{id}/last-reviewed` → `{version_id, number}` (both `null` if none): the other version of this document that this user most recently approved or returned.
- **Web:** in the editor, select words in the source of a submitted version and add a comment; a new draft shows the comments on the version it came from; a reviewer sees "You last reviewed vN. See what changed since then", which opens compare.
- **Proposed:** a note with each decision (`review_decisions {…, note}`) and comments on claims (`claim_id`, with M5).

### M12 Demo and measurement
- **In:** synthetic Alpha/Beta cases in `seed/` (an RFP, company passages, expected requirements and claim labels).
- **Out:**
  - an end-to-end Playwright run: create → generate → edit → submit → return → new draft → approve → export → compare;
  - recorded numbers (requirement recall, claim-state accuracy, gaps, render time), using the `engine-eval` skill.
- **No real client data.**

---

## 9. Shared types to add to `contracts/` (Proposed, team approval)

| Type | Fields | Used by |
|---|---|---|
| `VersionState` | draft, submitted, approved, returned, superseded | M2, M8, M11 |
| `ClaimState` | supported, partial, conflict, gap | M5, M7, M9, M11 |
| `Claim` | id, section_key, sentence, state, evidence[], regenerations | M5, M7, M9, M3 |
| `Evidence` | evidence_id, source_document_id, source_title, location, quote, approved_at | M4, M5, M7, M3 |
| `Requirement` | id, text, category, mandatory, source_location | M6, M7 |
| `SectionDraft` | markdown, claims[], charts[], gaps[], inputs[] | M7, M10 |
| `InputValue` | key, value, unit, source_note, supplied_by, supplied_at | M2, M3, M7 |
| `ChartSpec` | id, data rows, Vega-Lite spec | M7, M3, M9 |
| `FormatProblem` | section, message | M1, M2, M7, M8 |

---

## 10. Errors

**Error bodies**
- Every error is `{"detail": "<message for the user>"}`.
- A format problem adds the problems: `{"detail": "...", "problems": [{"section": "s-…" | null, "message": "..."}]}`.

| Status | When |
|---|---|
| 401 | Not logged in, or the session user no longer exists |
| 403 | Logged in, but the wrong role or not the draft's author |
| 404 | Not found, **or it belongs to another organization** (never say which) |
| 409 | Stale `expected_head`; not a draft; wrong state for a decision; a draft already exists; open gaps block approval |
| 422 | Invalid body; format problems; a bad picture; an unknown section in an order; an unknown export format |
| 500 | A tag doesn't match the database (logged with ids only; content not served) |
| 503 | Pandoc not available, so nothing was saved |

---

## 11. Settings and tools

| Environment variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | local PostgreSQL | Supabase: the session pooler on port 5432, `?sslmode=require`. Never the transaction pooler (6543). Each process keeps at most 5 connections (`app/db.py`), because the pooler's client limit is shared by everyone |
| `USE_FAKES` | `true` | Fake Memory, checker and model calls |
| `DEV_LOGIN` | `false` | Enables the dev login routes. Local and demo only |
| `SESSION_SECRET` | — | Required when `DEV_LOGIN` is off |
| `WEB_ORIGIN` | `http://localhost:3000` | The only origin CORS allows |
| `DOCUMENT_REPOS_DIR` | `~/.quorum/document-repos` | Where document repos live |
| `PANDOC_PATH` | found automatically | Pandoc for the format check |
| `QUARTO_PATH` | found automatically | Quarto for rendering |
| `TEMPLATES_DIR` | `templates/` in the repo | The Quarto extension and the company templates |
| `RENDER_DIR` | `~/.quorum/renders` | Where exported files are kept |
| `BACKUP_DIR` | `~/.quorum/backups` | Nightly `git bundle` backups, one folder per day |
| `BACKUP_KEEP_DAYS` | `7` | How many days of backups to keep |

**Tools**
- **Quarto 1.11.9**, which bundles Pandoc 3.10. Install it with `winget install --id Posit.Quarto --version 1.11.9`.
- **Python libraries:** pygit2, python-statemachine, Pillow and python-multipart.
- **Web:** openapi-typescript, CodeMirror 6, markdown-it (M8) and jsdiff (`diff` 9, M9).
- **CI:** the Python job doesn't install Quarto yet. Until a team PR adds `quarto-dev/quarto-actions/setup` (version 1.11.9), tests that save or submit are skipped in CI.

**Commands**
- API: `cd api && uv run uvicorn app.main:app --reload` (docs at http://localhost:8000/docs).
- Tests from the repo root: `uv run pytest`.
- Migrations: `cd api && uv run alembic upgrade head`.
