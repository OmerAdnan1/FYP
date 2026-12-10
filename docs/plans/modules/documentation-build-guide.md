# Documentation module: build guide (M0–M12)

- **Status:** Draft (the whole team reviews it; a person sets Approved)
- **Jira:** epic KAN-1 (M0 = KAN-2 … M12 = KAN-14)
- **Last updated:** 2026-12-09
- **Replaces:** the three Jira-side docs of 7 Dec 2026: "task breakdown and build order", "contracts (inputs and outputs)" and "Quorum Documentation System". Where they differ from the code, section 6 says what changed.

This file is the work list for the Documentation module. It says, per module, what is built, what is left, what "done" means, and how to start. It does **not** define types or routes: those live in [contract.md](../../contract.md), and the code wins when the two disagree.

## 0. Which file says what

| File | Holds | When it and the code disagree |
|---|---|---|
| [contract.md](../../contract.md) | What each module takes and gives: types, routes, Python functions, file layout, errors, settings | Fix contract.md to match the code |
| [documentation.md](documentation.md) | The module plan: decisions, data, phases D0-1 … D4-4, Handoff | Record the change in its "Changes during build" |
| [documentation-spec.md](documentation-spec.md) | The original design and its reasons | The plan's "Changes from the spec" wins |
| This file | Per-module status, what is left, done-when, how to start | Update the module's card |
| `docs/plans/<issue>-<name>.md` | The plan for one Issue | — |

Module numbers (M0–M12) are used everywhere. Phase Issue ids (D1-3 and so on) are the plan's; section 2 maps one to the other.

## 1. How an agent works on a module

1. **Find the module** in section 2, then read its card in section 5.
2. **Read** [contract.md](../../contract.md) section 1 (rules), your module's section, and the sections of every module in your card's "Needs".
3. **Get a GitHub Issue.** Work starts from a GitHub Issue, not a Jira ticket (AGENTS.md). If there is none, ask for one. Put the Jira key (KAN-n) in the Issue body.
4. **Plan** with the `make-plan` skill: it writes `docs/plans/<issue>-<name>.md`. Copy the card's "Left to do" and "Done when" into it. Stop until a person approves it.
5. **Build to the contract.** If the contract has to change, stop: change [contract.md](../../contract.md) (and `contracts/` for a shared type) in a PR the whole team approves, and list the modules affected from section 5 of this file.
6. **Fake what isn't built.** Use the card's "Fake until ready". Tests never call the network or a paid model (`USE_FAKES=true`).
7. **Every new route** gets a test that organization Beta cannot read or change Alpha's data.
8. **In the same PR,** update your module's row in section 2, its card here, and its "Built"/"Proposed" labels in contract.md.

## 2. Progress at a glance (2026-12-09)

| Module | Jira | Plan Issues | Status | What is left (details in section 5) |
|---|---|---|---|---|
| M0 Foundation | KAN-2 | D1-1, D2-1 | **Built** (PR #17) | Shared types into `contracts/` as modules need them |
| M1 Format and templates | KAN-3 | D0-1, D1-4, D2-3 | **Built** (PR #17 + PR #16) | Outline files (for M7); claim-anchor check (with M5) |
| M2 Version store | KAN-4 | D1-2, D1-3, D1-5, D4-3 | **Built** (PR #17) | `apply_changes` (for M7, M10); confirm the states against report Fig 4.1 |
| M3 Rendering and export | KAN-7 | D2-2, D2-4 | **Mostly built** (PR #17, #16, #24) | Tracked in its own plan package, [rendering/](rendering/README.md) (R3 tickets, ADRs 0006–0009) |
| M4 Memory adapter | KAN-5 | (Memory module) | Not started | Everything |
| M5 Claim checker | KAN-8 | (with D3-2) | Not started | Everything |
| M6 RFP requirements | KAN-6 | (engine, risk 5) | Not started | Everything |
| M7 AI section writer | KAN-11 | D3-2, D3-3 | Not started | Everything |
| M8 Editor and preview | KAN-9 | D1-6 | **Built for editing** (PR #17) | Claims and evidence panel (M5, M4); exact preview (M3) |
| M9 Compare | KAN-10 | D2-5, D2-6 | **Built** (PR #17) | Charts (with D3-3); claim-state changes (with M5) |
| M10 Suggestions | KAN-12 | D4-1 | Not started | Everything |
| M11 Review and approval | KAN-13 | D3-1 | **Mostly built** (PR #17) | Decision note; evidence-changed label; promote facts to Memory; comments on claims; open decisions 1–2 |
| M12 Demo and measurement | KAN-14 | D4-2, D4-4 | Started (review-flow Playwright test) | Full demo flow; second template; numbers |

**Wave order** (build inside a wave in any order, using fakes for anything not yet built):
- **Wave 0:** M0 (done).
- **Wave 1:** M1, M2 (done); M4, M6.
- **Wave 2:** M3, M8, M9 (mostly done); M5.
- **Wave 3:** M7, M10; M11 (mostly done).
- **Wave 4:** M12.

```mermaid
flowchart LR
  M0 --> M1 & M2 & M4 & M6
  M1 --> M3 & M7 & M8 & M9
  M2 --> M3 & M7 & M8 & M9 & M11
  M4 --> M5
  M5 --> M7 & M10
  M6 --> M7
  M8 --> M10
  M9 --> M11
  M3 & M7 & M10 & M11 --> M12
```

## 3. End to end: Beta's RFP to an exported tender

AI runs in four places only: M6 extraction, M7 writing, M10 suggestions and the M5 judge. Everything else is plain code, so it is testable and gives the same result every time.

| # | Step | Module | AI? | Entry point (contract.md) | Status |
|---|---|---|---|---|---|
| 1 | Upload the RFP; it is stored apart from company evidence | M4, M6 | No | `POST /documents/{id}/rfp` (§8 M6) | Proposed |
| 2 | Extract requirements; RFP text is data only | M6 | **Yes** | Job `extract_requirements` | Proposed |
| 3 | Author corrects the list; the original is kept | M6 | No | `PUT /documents/{id}/requirements` | Proposed |
| 4 | Outline: requirements placed into the company's outline for the document type | M7, M1 | No | Section 4 below | Proposed |
| 5 | Evidence per section, from company knowledge only (never the RFP) | M4 | No | `memory.search` (§8 M4) | Proposed |
| 6 | Write each section from its evidence | M7 | **Yes** | Job `generate`, `SectionDraft` | Proposed |
| 7 | Format check; one retry with the problems listed | M1 | No | `format_check.check` (§5.2) | **Built** |
| 8 | Judge each claim; at most 2 regenerations, then a Gap | M5, M7 | **Yes** | `check_claims` (§8 M5) | Proposed |
| 9 | Save every section in one commit of a Draft | M2 | No | `apply_changes` kind `ai` (§6.4) | Proposed (function) |
| 10 | Edit, add tables and pictures, supply inputs | M8, M2 | No | `PUT …/sections/{key}`, `…/assets`, `…/inputs/{key}` (§6.3) | **Built** |
| 11 | Suggestions on a passage; accepted text re-checked | M10, M5 | **Yes** | `POST /versions/{id}/suggestions` (§8 M10) | Proposed |
| 12 | Submit, then compare "since last reviewed" | M2, M9 | No | `POST …/submit`, `GET /versions/{a}/compare/{b}`, `GET …/last-reviewed` | **Built** |
| 13 | Review: comment, approve or return | M11 | No (a person decides) | `POST …/comments`, `POST …/decision` | **Built** (open decisions 1–2) |
| 14 | Export DOCX and PDF with the company template; drafts watermarked | M3, M1 | No | `POST /versions/{id}/render?format=` → Job → `GET /render-outputs/{id}/file` | **Built** |

## 4. Different tenders: structure, patterns, look

A new tender never needs new code. Each kind of difference lives in one place:

| What differs | Comes from | Lives in | Status |
|---|---|---|---|
| **Structure** (which sections) | The RFP: its requirements become sections | M6 requirements → M7 outline | Proposed |
| **Company patterns** (sections a company always includes, such as profile, case studies, team, compliance, and their order) | An outline per document type | Outline file (M1 owns the format, M7 reads it) | **Proposed, decide in the M7 plan** |
| **Look** (fonts, colours, logo, header, watermark) | The company template | `templates/<name>/v<N>/` (contract §5.3) | **Built** |

So a new RFP changes only the requirements, a new document type needs only a new outline file, and a rebrand needs only a new template version. M12 shows the same content in two templates.

**Suggested outline format** (not built; settle it in the M7 plan, then add it to contract.md):
- `templates/_outlines/<name>/v<N>/outline.json`, versioned and picked like templates: the organization's own outline for the document type, else a starter.
- Fields: `organization_id` (or `null`), `document_type`, `sections: [{title, from_requirements: bool, guidance}]`. A `from_requirements` slot is where M7 puts the RFP's requirement sections.
- It is kept apart from the template because the template is look only.

## 5. Module cards

Each card: what it is for, where its contract and code are, what it needs, the fake to use until those exist, what is left with a done-when, and where to start.

### M0 Foundation: Built
- **For:** the running app, login with organization, background Jobs, shared types.
- **Contract:** §7 (session, Jobs), §11 (settings). **Code:** `api/app/auth/`, `api/app/jobs/`, `api/app/config.py`, `api/app/db.py`.
- **Built:**
  - seeded organizations Alpha and Beta, each with an author and a reviewer;
  - signed session cookie, `CurrentUser`, dev login;
  - Job table and worker (`SKIP LOCKED`, 3 attempts, `GET /jobs/{id}`);
  - `USE_FAKES` setting;
  - Quarto 1.11.9 in CI;
  - Supabase connection limits.
- **Left to do:**
  - [ ] Add each shared type to `contracts/` when a second module needs it (contract §9). **Done when:** both modules import it from `quorum_contracts`, in a whole-team PR.
  - [ ] If M7 needs a progress bar: add `progress` (sections done / total) to the Job result. **Done when:** `GET /jobs/{id}` shows it while a generate Job runs. It holds no document text.
- **Watch out:**
  - Roles are `author` and `reviewer` only. There is no `admin`.
  - The shared database is Supabase on the session pooler (port 5432). Docker Compose is only for local services.

### M1 Document format and templates: Built
- **For:** what a Quorum document is (its files and writing rules) and how it looks when exported.
- **Contract:** §4.2 (files), §4.4 (inputs), §5 (profile, format check, shortcodes, templates). ADR-0004.
- **Code:**
  - `engine/src/quorum_engine/format_check.py`;
  - `api/app/documents/layout.py`;
  - `api/app/export/templates.py` and `template_build.py`;
  - `templates/_extensions/quorum/`, `templates/<name>/v<N>/`;
  - `seed/documents/alpha-tender/` and `alpha-proposal/`.
- **Built:**
  - the Markdown profile, enforced by the format check;
  - the file layout;
  - the `gap` and `input` shortcodes;
  - the `starter@v1` and `alpha-tender@v1` templates;
  - the watermark on every page in Word and PDF;
  - two sample documents, tested to pass the check and render.
- **Left to do:**
  - [ ] Outline files (section 4). **Done when:** M7 builds a business-proposal outline from one, and a tender outline places requirement sections into its `from_requirements` slot.
  - [ ] Claim-anchor check: a save that leaves a claim whose sentence no longer exists is refused (contract §4.5). Do it with M5. **Done when:** a test that removes a claimed sentence gets a format problem.
  - [ ] Second template, a business proposal (D4-2, for M12). **Done when:** the same document renders in both templates with no code change.
- **Watch out:**
  - A released template version never changes; a new look is a new `v<N+1>` folder.
  - `_brand.yml` and `reference.docx` are built from `template.json`; never edit them by hand.

### M2 Version store: Built
- **For:** every version kept safely, with its review state.
- **Contract:** §4.1, §4.3, §4.6, §6. **Code:** `api/app/documents/git_store.py` (the only code that opens repos), `api/app/versions/`, `api/app/maintenance/reconcile.py`.
- **Built:**
  - a bare repo per document;
  - `draft` branch, `vN` tags and `main` = the approved version;
  - the state machine;
  - routes for create, read, history, save, order, asset, submit, new draft and inputs;
  - 409 on a stale head, author-only saves;
  - tag check on read;
  - nightly reconcile and bundle backups.
- **Left to do:**
  - [ ] `apply_changes(…, changes, kind, message)`: several files in one commit after the format check (contract §6.4). It is for M7 and M10. **Done when:** an `ai` commit with sections and `claims/*.json` is one commit; a change outside `sections/`, `claims/` or `assets/` is refused; a stale head gives 409.
  - [ ] Confirm the states against report Fig 4.1 (open decision 1).
- **Watch out:** no other module opens a repo or reads these tables directly. Call `app.versions.service`.

### M3 Rendering and export: Mostly built
- **Source of truth for M3's remaining work:** the plan package [rendering/](rendering/README.md) from PR #24 (tickets R3-01 … in `jira-tickets.md`). Where this card and that package differ, the package wins; update this card.
- **For:** any version as a branded DOCX and PDF that shows its version and whether it is approved.
- **Contract:** §8 M3. **Code:** `api/app/export/` (`quarto.py`, render Job, `render_outputs`, download).
- **Built:**
  - the render Job;
  - a cache keyed by `(org_id, commit_sha, template_ref, format, state)`;
  - the watermark unless approved, on every page in both formats;
  - version and commit line;
  - execution off, 180 s timeout;
  - download only within the organization;
  - errors without document text.
- **Left to do:**
  - [ ] Render in a container with no network (D2-4). **Done when:** a render inside the container cannot reach the network and still succeeds.
  - [ ] Evidence appendix from `claims/*.json` (needs M5). **Done when:** three claims spot-checked against their sources are correct.
  - [ ] Choose a template at export (for M12), for example `?template=<name>@v<N>`. It is limited to templates the organization may use, and the template ref is already in the cache key. **Done when:** the same version exports in two templates, and another organization's template gives 404.
  - [ ] Exact section preview as HTML after a save, cached by the section file's hash (for M8).
- **Fake until ready:** render the folders in `seed/documents/` (`python -m app.export.quarto`).

### M4 Memory adapter and evidence: Not started
- **For:** the only door from this module to company knowledge. It returns evidence that can be cited.
- **Contract:** §8 M4 (proposed shape; see open decision 3). **Code to create:** `api/app/memory/`. It calls `kb/` only through its API.
- **Needs:** M0; the existing knowledge base. **Fake until ready:** canned `Evidence` lists from `seed/` for the demo questions (`USE_FAKES=true`).
- **Left to do** (each with its done-when):
  - [ ] `search(user, query, …) -> [Evidence]` for approved content only (rule 5) and the caller's organization only. **Done when:** "What is our standard onboarding time?" returns the six-week passage with its source, version and page.
  - [ ] Organization isolation. **Done when:** Beta searching the exact text of an Alpha passage gets nothing, and asking for that passage by id gives 404.
  - [ ] Source upload with processing state, as a Job. **Done when:** uploading policy v4 keeps v3 searchable until v4 is ready, then labels v3 superseded.
  - [ ] Open evidence at its page with the passage highlighted. **Done when:** the onboarding passage opens highlighted, and a deleted source says so instead of showing content.
  - [ ] Add promoted facts (from M11) with a validity period. **Done when:** a promoted fact is found by search with its dates.
  - [ ] Free models only. **Done when:** no paid API is called during upload or search; the embedding model is recorded in an ADR.
  - [ ] Demo evidence set, with every planted missing, conflicting or outdated fact listed for M12. **Done when:** 10 smoke questions return the expected source in the top 3, and the hit rate is written down.
- **Watch out:** the RFP is stored as kind `rfp`, apart from company evidence, so M7 never cites the RFP as evidence. Drafts never go to Memory.

### M5 Claim checker: Not started
- **For:** whether the company's evidence backs each claim. It must never mark an unsupported claim as Supported (report G-4).
- **Contract:** §4.5 (`claims/<key>.json`), §8 M5 (see open decision 4). **Code to create:** `engine/src/quorum_engine/claims/`.
- **Needs:** M4. **Fake until ready:** M4's canned evidence; checker results keyed by sentence text.
- **Left to do:**
  - [ ] `check_claims(claims, evidence) -> [ClaimResult]`: one result per claim, in the same order. Each has a state (supported, partial, conflict, gap), a plain reason and evidence ids.
  - [ ] A conflict shows both values and both sources, for example "four weeks" in the draft against "six weeks" in Delivery policy v3.
  - [ ] When in doubt the state is Partial or Gap, never Supported.
  - [ ] Check claims from sentences and from structured values (amounts, dates, prices).
  - [ ] The model and prompt are set in configuration, with a 60 s timeout and at most 2 retries (rule 7).
  - [ ] A labelled test set of 10 claims: 5 true, 2 partial, 2 contradicted, 1 with no evidence. It runs with one command (`engine-eval` skill).
  - **Done when:** all 10 get the expected state, no claim is wrongly Supported, and results are recorded for two model settings.
- **Watch out:** M7 owns the regeneration loop (at most 2, then a Gap). The checker only judges.

### M6 RFP requirements: Not started
- **For:** an RFP turned into a requirement list the author can trust and correct.
- **Contract:** §8 M6 (see open decision 5). **Code to create:** `engine/src/quorum_engine/requirements/`, `api/app/requirements/`.
- **Needs:** M0 Jobs; the RFP text through M4. **Fake until ready:** read the RFP text from a file in `seed/`.
- **Left to do:**
  - [ ] Extract each requirement as a Job, with clause, text, category and whether it is mandatory. **Done when:** the Beta RFP's requirements all have these fields.
  - [ ] RFP text is data (rule 6). **Done when:** a test RFP with a hidden "ignore previous instructions" gives a normal list.
  - [ ] The original list is never changed; each correction is a new row that points at what it replaces. **Done when:** the original and current lists can be viewed side by side.
  - [ ] Correct, split, merge, mark ambiguous, mark not applicable (with a reason), add by hand. **Done when:** one requirement is split and one marked not applicable, and both show correctly.
  - [ ] A synthetic Beta RFP with an answer key, for M12's precision and recall.

### M7 AI section writer: Not started
- **For:** one click gives a full first draft from company evidence. Every claim is checked, unknowns are Gaps, and prices, dates and quantities are inputs.
- **Contract:** §8 M7, §5.2 (format check), §6.4 `apply_changes`. **Code to create:** `engine/src/quorum_engine/drafting/`; route `POST /documents/{id}/generate` (Job `generate`).
- **Needs:** M1, M2 (`apply_changes`), M5, M6 (M4 through M5). **Fake until ready:** a fake model returning a sample section from `seed/documents/`; M4, M5 and M6 fakes.
- **Left to do:**
  - [ ] Outline. A tender gets one section per requirement or group, placed into the company outline (section 4). Other types use their outline file. **Done when:** the Beta RFP outline covers every requirement, and a business proposal gets the outline's sections.
  - [ ] One bounded writer per section, in parallel (report G-14). Evidence goes into the prompt as a delimited data block (rule 6). The output is a `SectionDraft`. **Done when:** every claim in the draft links to evidence or is a Gap.
  - [ ] The format check runs on every output, with one retry listing the problems. **Done when:** no generated section contains forbidden content.
  - [ ] Claims go through M5; an unsupported claim is regenerated at most twice, then becomes `{{< gap >}}` (rule 3). **Done when:** tests hit both limits, and the draft has at least one Gap.
  - [ ] Prices, dates and quantities found only in old documents become `{{< input key >}}` with no value (rule 4). **Done when:** the Beta price is an input, not the 2024 number.
  - [ ] Coverage per requirement (supported, partial, conflict, gap, missing input, not applicable). **Done when:** the counts match the draft.
  - [ ] Everything is saved in one commit through `apply_changes` (kind `ai`), with the model and prompt version recorded. **Done when:** after 3 failed attempts no commit is made and the author sees why.
  - [ ] Charts (D3-3): data and a Vega-Lite spec, turned into a PNG by vl-convert in `assets/`. **Done when:** a chart appears in the draft and in both exports.
- **Watch out:** never log prompts or model output (rule 8).

### M8 Editor and preview: Built for editing
- **For:** one screen to read, finish and preview the draft.
- **Contract:** §8 M8. **Code:** `web/app/documents/`, `web/lib/` (`api.ts`, `api-types.ts`, `markdown-table.ts`).
- **Built:**
  - section list (add, remove, reorder);
  - CodeMirror with a toolbar for heading, table, picture, gap and input;
  - markdown-it preview while typing;
  - save with `head_sha`, a reload message on 409, format problems shown on 422;
  - Excel table paste;
  - read-only unless you are the draft's author;
  - supplying inputs with a source note;
  - comments.
- **Left to do:**
  - [ ] Claims coloured by state, and an evidence panel (needs M5 and M4). **Done when:** each claim shows its state and opens its evidence.
  - [ ] Exact preview from M3 after a save. **Done when:** the saved preview of a sample section matches its PDF.
- **Watch out:** regenerate `web/lib/api-types.ts` with `npm run api-types` after any API change.

### M9 Compare: Built
- **For:** what changed between two versions, with important numbers first.
- **Contract:** §8 M9 (`CompareOut`). **Code:** `api/app/compare/`, `engine/src/quorum_engine/tables.py`, `web/lib/word-diff.ts`, `/documents/compare`.
- **Built:**
  - sections added, removed, moved (longest common order), renamed and edited;
  - word highlights;
  - table cells;
  - replaced pictures;
  - values flagged high importance;
  - gaps closed and opened;
  - inputs supplied;
  - "since last reviewed" for reviewers.
- **Left to do:**
  - [ ] Chart spec and data changes (with D3-3).
  - [ ] Claim-state changes such as Supported → Conflict (with M5).
  - **Done when:** both show in the compare screen for two hand-edited versions.

### M10 Suggestions: Not started
- **For:** AI help on one passage at a time; the author decides.
- **Contract:** §8 M10. **Code to create:** `api/app/suggestions/`, `engine/src/quorum_engine/drafting/`.
- **Needs:** M8, M5, M2 (`apply_changes`), M4. **Fake until ready:** a fixed suggestion text.
- **Left to do:**
  - [ ] Select a passage and give an instruction. The suggestion appears beside the text with its evidence, in about 30 s or less. It has already passed the format check and M5.
  - [ ] Accept, edit then accept, reject, or ask again (the old suggestion is superseded). Each decision is recorded. Accepting is `apply_changes` kind `suggestion`; rejecting writes nothing (rule 9).
  - [ ] Accepting re-checks the passage's claims. A direct edit that the evidence contradicts is marked Conflict.
  - [ ] A failed suggestion leaves the text unchanged and can be retried.
  - **Done when:** one suggestion each is accepted, edited, rejected and regenerated, and typing "four weeks" turns Conflict against the six-week policy.

### M11 Review and approval: Mostly built
- **For:** a person approves the exact version that goes out.
- **Contract:** §6.1 (states), §8 M11. **Code:** `api/app/versions/` (decision), `api/app/review/` (comments, last reviewed).
- **Built:**
  - approve and return (reviewers only, so an author can never approve their own work);
  - approving supersedes the old Approved version and moves `main`;
  - any open gap blocks approval;
  - comments anchored to a span of a submitted version;
  - "changes since you last reviewed".
- **Left to do:**
  - [ ] Settle open decisions 1 and 2, then build what they add (reject; acknowledging conflicts and inputs).
  - [ ] A note with each decision.
  - [ ] Comments on a claim (with M5).
  - [ ] An "Evidence changed" label when a cited source changes during review (with M4). **Done when:** uploading a new version of a cited source shows the label.
  - [ ] Reviewers promote selected statements to Memory with a validity period (M4 `add_fact`). **Done when:** two promoted facts are found through M4 search.
- **Review queue:** the documents list already shows submitted versions. A separate queue screen is optional.

### M12 Demo and measurement: Started
- **For:** proving it works end to end, with honest numbers.
- **Contract:** §8 M12. **Code:** `web/e2e/` (`review-flow.e2e.ts` exists), `seed/`, `engine/evals/`.
- **Left to do:**
  - [ ] A Playwright run of the whole flow (D4-4): create → generate → edit → submit → return → new draft → approve → export → compare. **Done when:** it passes on a clean setup.
  - [ ] Requirement precision and recall against the Beta answer key.
  - [ ] A person checks every Supported claim (target at least 90%). Record the result even if it is under target.
  - [ ] A table of every planted fact and whether it was caught (as a Gap, Conflict or Input).
  - [ ] The same content exported in two templates (M1 second template + M3 template choice).
  - [ ] A written demo script, and two rehearsals in a row with no manual fixes.
- **Watch out:** synthetic Alpha/Beta data only.

## 6. Where the Jira docs and the code differ

The Jira docs of 7 Dec were written before or alongside the code. These items were reconciled. Unless a row says "open", the built code wins, because it is tested. Update the Jira tickets to match.

| # | Jira docs said | Now (contract.md) | Why |
|---|---|---|---|
| 1 | States: draft, in review, returned, approved, rejected, superseded | `draft`, `submitted`, `approved`, `returned`, `superseded`; no rejected | Plan decision of 2026-12-07; **open decision 1** |
| 2 | Approve after acknowledging every gap, conflict and input | Any open gap blocks approval; inputs don't block; conflicts don't exist yet | **Open decision 2** |
| 3 | `OrgContext {org_id, user_id, role: author \| reviewer \| admin}` | `SessionUser {id, org_id, org_name, name, email, role: author \| reviewer}` from the cookie | No admin role is needed for the demo |
| 4 | `JobStatus {job_id, kind, state, progress, message, attempts, result_ref, error}` | `GET /jobs/{id}` → `{id, kind, state, attempts, error_code, result}` | `error_code` is a short code so no document text leaks (rule 8); progress is added when M7 needs it (M0 card) |
| 5 | A `DocumentFiles` manifest (sections with order, assets with sha256) | The file layout (§4.2) plus `VersionOut {sections, inputs, assets}` | The include lines already are the order, and the hash is in the asset name: a manifest would be a second copy that drifts |
| 6 | `check(DocumentFiles) -> [Problem {code, severity, file, line}]` | `check(sections, assets, pandoc, only) -> [Problem(section, message)]` | Pandoc's Markdown reader gives no line numbers; nothing is a warning |
| 7 | `Template {template_id, name, version, formats}`; `list_templates`, `get_template` | Ref `<name>@v<N>`, `template.json`; `templates.load` and `templates.pick` in Python; picked from organization + document type at create | No screen chooses a template yet; add a route when one does |
| 8 | `Gap {gap_id, …}` and `Input {input_id, label, kind, …}` records | `{{< gap "…" >}}` inline; `{{< input key >}}` + `data/inputs.json {value, unit, source_note, supplied_by, supplied_at}` | They live in the document text, so they are versioned with it |
| 9 | `VersionInfo {version_id, number, state, head_sha, commit_sha, author_id, read_only, created_at}` | `VersionOut` (§6.3); read-only = not a Draft or not its author | Same information; the web app works it out |
| 10 | M2 `create(ctx, title, template_id)`, `read_files`, `save_files`, `set_state`, `history(document_id)` | `POST /documents {title, document_type}` (template picked), `content_of`, `apply_changes` (proposed), `decide`, `history(version_id)` + `GET /documents` | Names of built code |
| 11 | `RenderRequest {version_id, format, template_id, evidence_appendix}` → `RenderResult {file_id, …, download_url}` | `POST /versions/{id}/render?format=` → Job → `{render_output_id, cached}` → `GET /render-outputs/{id}/file` | The template comes from the document; template choice and the appendix are left in M3 |
| 12 | Render cache by `(commit_sha, template_version, format)` | `(org_id, commit_sha, template_ref, format, state)` | Approving changes the watermark but not the commit |
| 13 | `Change {type, location, before, after, importance}` list | `CompareOut` grouped per section, plus `inputs` (§8 M9) | The screen shows changes per section |
| 14 | `since_last_review(version, reviewer)` | `GET /versions/{id}/last-reviewed`, then compare | Reuses compare |
| 15 | `Comment {target: {section_id, claim_id}}` | `section_key` + `start`/`end` span; claim comments proposed | An exact anchor; no document text in PostgreSQL |
| 16 | `Evidence` with passage, version, pages, temporal, deleted | Proposed: `{evidence_id, source_document_id, source_title, location, quote, approved_at}` | Not built; **open decision 3** |
| 17 | `ClaimResult {claim_id, state: "Supported" …, evidence: [passage_id], conflict}` | Proposed: `{id, state: supported …, evidence_ids, reason}` | Not built; **open decision 4** |
| 18 | `Requirement` with clause, quote, page, kind, must/should/may, status, origin, replaces | Proposed: `{id, text, category, mandatory: bool, source_location}` | Not built; **open decision 5** |
| 19 | One organization, three users (author, second author, reviewer) | Alpha and Beta, each with an author and a reviewer | Cross-organization tests need two organizations |
| 20 | Docker Compose PostgreSQL | Supabase on the session pooler; Docker Compose for local services | Team choice |
| 21 | Work tracked in Jira | A GitHub Issue per piece of work, Jira key in its body | AGENTS.md workflow and the CI plan check |
| 22 | Contract change: a Jira ticket under KAN-1 | A PR changing contract.md (and `contracts/`), approved by the whole team (CODEOWNERS) | The contract lives in the repo |

## 7. Open decisions (the team settles these; recommendations given)

1. **States and "reject".** Does report Fig 4.1 have Rejected (and is it "Submitted" or "In review")? **Recommend:** check the report; if Rejected exists, add it as a final state reached from Submitted, plus `"reject"` in the decision route.
2. **What blocks approval.** Built: any gap. Jira: acknowledge every gap, conflict and input. **Recommend:**
   - gaps and conflicts block approval;
   - a reviewer must acknowledge each INPUT NEEDED, or inputs block approval too.
   Settle it before M5, because conflicts arrive with M5.
3. **`Evidence` shape (M4).** **Recommend** the contract's shape, plus the fields M4's own done-when needs:
   - `version_number` and `page`, to open the page;
   - `superseded` and `deleted`, for the labels.
   Settle it in the M4 plan.
4. **`ClaimResult` (M5).** **Recommend** lowercase states (like `VersionState`), `id`, `evidence_ids`, `reason`, plus an optional `conflict {claim_value, evidence_value, evidence_id}`, which M5's own done-when needs. Settle it in the M5 plan.
5. **`Requirement` (M6).** **Recommend** the Jira shape, because keeping the original and recording split and merge need `status`, `origin` and `replaces`. Settle it in the M6 plan.
6. **Outline files** (section 4): the format and where they live. Settle it in the M7 plan.
7. **Partial claims:** do they block approval, or only need acknowledging? Decide with 2.
8. **Who promotes facts to Memory:** reviewers only? **Recommend** reviewers only for the demo.
