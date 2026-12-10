# Plan: Guided flow UI for Documentation, on demo data first (#42)

- **Status:** In progress. Approved by Syed Saad Asif, 2026-12-10.
- **Issue:** #42 · **Module plan:** [docs/plans/modules/documentation.md](modules/documentation.md)
- **Branch:** `feat/42-guided-flow-ui`, stacked on `feat/m10-suggestions` (see Changes during build)
- **Report refs:** FR-13, FR-14 (tender sections from requirements), G-4, G-6, G-15, Fig 4.1
- **Owner:** <name>
- **Design source:** "Quorum Documentation module UI mockups - Guided flow.pdf" (8 screens). Add it to `docs/design/` when the plan is approved, so the PR can link it.

<!-- Status: Draft → Approved (a person sets this) → In progress → Done. -->

## Goal and done when
An author follows one guided flow per document, as in the mockups: **Projects → Brief → Template → Requirements → Evidence → Checklist → Draft → Review → Export**, with a stepper on every screen. Screens that already have an API (Draft, Review, Export, versions, comments, suggestions, coverage) use it. Screens with no API yet (Projects stages, Brief, Template, Requirements, Evidence, Checklist) read **typed demo fixtures**, show a visible "Demo data" label, and keep edits only in the page until their backend exists.

Done when:
- `/projects` shows the list, the "pick up where you left off" card and the filters (mockup p1). Real documents appear in the list; demo projects appear only when `NEXT_PUBLIC_DEMO_DATA=true`.
- `/projects/[id]` shows the stepper, "your next step" with open items, the three count cards and the versions timeline (p2).
- `/projects/new` and the Template, Requirements, Evidence and Checklist steps match p3–p7 on demo data, with Back / Continue between them.
- The Draft step is the existing editor in the new three-column layout (p8): sections with open-item badges, editor and preview, suggestion box, and right-hand tabs Versions · Claims · Comments. Everything that works today still works.
- One shared look (colours, type, buttons, badges, stepper) is used on every screen.
- `npm run lint`, `typecheck`, `test`, `build` and the existing Playwright flows pass. One new Playwright flow walks Projects → Brief → … → Checklist on demo data.

## Out of scope
- Any backend: no project table, RFP upload, requirement extraction or editing, per-requirement evidence route, or checklist route. Each one gets its own plan later; this plan only defines the TypeScript shapes the screens expect, to guide those plans.
- WYSIWYG editing. The Draft step keeps CodeMirror plus the preview (module plan: Milkdown is a later upgrade). Claim highlights are shown in the preview, not in the source.
- Saving wizard edits. On demo data, "Save and exit" goes back to the list and the edits are gone. The screen says so.
- Dark mode, mobile layout below 1024 px (the demo runs on a laptop).

## Changes from the mockups
| Mockup | This plan | Why |
|---|---|---|
| Evidence and Checklist labels "Backed / Partly / Disagree / Nothing found / Missing" | **Supported / Partial / Conflict / Gap**, with the mockup's colours | Rule 3 and `web.md`: claim states always show their exact name |
| "Found USD 34 per seat in Price list 2024" is shown as a value | The old value is shown as a **quoted source only**, never prefilled in an input box; the status is "Missing input: you enter it" | Rule 4 |
| People's names ("Hassan Ali", "Bilal Shah") | Names of the seeded Alpha users | `seed/README.md`: only synthetic seed data |
| Editor shows formatted text with highlighted claims | Source editor plus a preview with claim highlights | WYSIWYG is out of scope (module plan) |
| Toolbar "Heading / Table / Picture / Mark as missing / Ask for an input" | Reuses the existing source-editor toolbar, restyled; "Mark as missing" and "Ask for an input" insert the existing `gap` / `input` shortcodes | No new format; the format check already allows both |

## Approach
1. **Look first.** Add design tokens to `globals.css` with Tailwind v4 `@theme` (teal brand `#0f5c55`, page `#f4f5f7`, state colours for Supported, Partial, Conflict, Gap and Input). Font: IBM Plex Sans via `next/font/google` (built into Next.js, no new package). A few small components in `web/components/ui/`: `Button`, `Badge` (with the state variants), `Card`, `Stepper`, `StageBar` (the 8-segment stage bar), `AppHeader` (logo, Projects / Knowledge, org, avatar). Plain Tailwind, no shadcn install, because we need only these few; shadcn can come later without changing the screens.
2. **One data seam.** `web/lib/projects/` holds:
   - `types.ts`: `Project`, `Stage`, `Requirement`, `RequirementGroup`, `EvidenceRow`, `ChecklistItem`, `OpenItem`. These are the shapes the later backend plans should return.
   - `demo-data.ts`: synthetic Alpha/Beta fixtures for the six mockup projects and the Beta tender (taken from the mockups, renamed where needed, and aligned with `seed/requirements/beta-rfp-2026-21.json`).
   - `source.ts`: `listProjects()`, `getProject(id)`, `getRequirements(id)`, `getEvidence(id)`, `getChecklist(id)`. Each one returns real data where an API exists (documents, versions, coverage) and demo fixtures otherwise, and marks the result `{ data, demo: boolean }` so the screen can show the "Demo data" label. When a backend lands, only its function in `source.ts` changes.
   - `stages.ts`: pure functions with tests: the stage of a project from its latest version state, the stage-bar segments, open-item counts, list filters, and the "next step" sentence.
3. **Mapping real documents to projects.** A real `DocumentSummary` is a project at stage Draft, Review or Export, from its latest version: Draft → Draft, Submitted → Review, Returned → Draft (shown as "Returned · vN"), Approved → Export. Open items come from `/documents/{id}/coverage` (Partial, Conflict, Gap counts) and the empty inputs in `VersionOut.inputs`.
4. **Routes** (App Router, feature folders):
   - `app/projects/page.tsx` list · `app/projects/[projectId]/page.tsx` overview
   - `app/projects/new/page.tsx` Brief · `app/projects/[projectId]/{template,requirements,evidence,checklist}/page.tsx`
   - The Draft step stays at `app/documents/versions/[versionId]` so existing links and e2e tests keep working. It gets the stepper header and the new layout. `/` and `/documents` redirect to `/projects`.
   - A shared `StepFrame` component (`app/projects/step-frame.tsx`) draws the header, stepper and the sticky Back / Continue footer; each step page renders it (see Changes during build).
5. **Draft editor relayout.** `version-editor.tsx` is 417 lines; split the layout into `editor-layout.tsx` (three columns) and `right-tabs.tsx` (Versions = existing `history-panel`, Claims = coverage list, Comments = existing `comments-panel`). The existing `inputs-panel`, `suggest-panel`, `generate-panel`, `export-buttons` and `version-actions` keep their logic and only get the new classes and positions. The top bar gets "Preview export" and "Submit vN for review" as in p8.
6. **Wizard state on demo data.** Each step keeps its edits in React state, and the URL carries the project id. Requirement actions (edit, split, merge, not applicable, move to group) work on that state with pure, tested functions in `web/lib/projects/requirements.ts`, so the later backend can reuse the same rules (e.g. "the first extraction is always kept").

## Files
| File | New / changed | What |
|---|---|---|
| `web/app/globals.css` | changed | `@theme` tokens, state badge classes; preview claim highlight classes |
| `web/app/layout.tsx` | changed | font, page background |
| `web/components/ui/{button,badge,card,stepper,stage-bar,app-header}.tsx` | new | shared look |
| `web/components/ui/{steps,badge-tones,initials}.ts` + `.test.ts` | new | the components' logic, tested |
| `web/lib/projects/{types,demo-data,source,stages,requirements}.ts` | new | data seam and pure logic |
| `web/lib/projects/{stages,requirements,source,demo-data}.test.ts` | new | Vitest |
| `web/app/projects/page.tsx`, `projects-table.tsx`, `resume-card.tsx` | new | p1 |
| `web/lib/projects/format.ts` + test, `web/components/ui/demo-notice.tsx`, `web/e2e/projects-list.e2e.ts` | new | "Updated" wording, open-item counts, the Demo data label, task 4's e2e |
| `web/app/projects/[projectId]/{page,project-overview,next-step-card,versions-timeline}.tsx` | new | p2 |
| `web/app/projects/{step-frame.tsx,use-project.ts,load-message.tsx}` | new | the shared step frame (stepper, Save and exit, Back / action footer), project loading, load states |
| `web/e2e/project-overview.e2e.ts` | new | task 5's e2e |
| `web/app/projects/new/{page,brief-form,rfp-file-field}.tsx` | new | p3 |
| `web/lib/projects/{brief,templates}.ts` + tests, `web/components/ui/field.tsx` | new | brief checks; outlines and looks mirrored from `templates/`; labelled form field |
| `web/app/projects/[projectId]/template/{page,template-step,type-picker,look-picker,outline-panel}.tsx` | new | p4 |
| `web/app/projects/[projectId]/requirements/{page,requirements-step,requirement-group,requirement-row,requirement-actions,rfp-clause-panel,add-requirement-form,original-list,requirement-notices}.tsx` | new | p5 |
| `web/app/projects/[projectId]/evidence/{page,evidence-step,evidence-summary,evidence-table,sources-card}.tsx`, `web/lib/projects/evidence.ts` + test | new | p6 |
| `web/app/projects/[projectId]/checklist/{page,checklist-step,must-include-list,inputs-card}.tsx`, `web/lib/projects/checklist.ts` + test | new | p7 |
| `web/app/documents/versions/[versionId]/{version-editor.tsx (changed), editor-header.tsx, side-panels.tsx (new)}` | changed / new | p8 relayout, no logic change |
| `web/app/page.tsx` | changed | redirect to `/projects` |
| `web/playwright.config.ts` | changed | web server runs with `NEXT_PUBLIC_DEMO_DATA=true` |
| `web/e2e/guided-flow.e2e.ts` | new | demo walk-through |
| `web/.env.example` | changed by a person | `NEXT_PUBLIC_DEMO_DATA=true` (the agent can't edit `.env*` files) |
| `docs/context/codemap.md`, `glossary.md` | changed | new folders; terms Project, Stage, Brief, Checklist |

## Contracts and migrations
None. `contracts/` and the API are not touched. `lib/projects/types.ts` is web-only; the later backend plans propose the real contracts.

## Report rules check
| Rule | How this plan respects it |
|---|---|
| 1 org_id from session | The browser never sends `org_id`; real calls use the existing session cookie. Demo fixtures are only Alpha's. |
| 2 submitted versions never change | Overview and editor show Submitted / Approved versions read-only, with "Any edit after that starts vN+1", as today. |
| 3 claim states | Exact names Supported, Partial, Conflict, Gap everywhere, in text, not colour alone (see "Changes from the mockups"). |
| 4 missing input | Old prices are shown only as a quoted source; input boxes start empty; blank stays "Input needed" in the draft. |
| 5 drafts are never evidence | The Evidence screen lists only approved sources; the copy "the RFP is never used as evidence" stays. No change to Memory calls. |
| 6 document text is data | Brief upload on demo data reads only the file name and size in the browser; nothing is parsed or sent. The "1 line looked like an instruction and was ignored" notice is shown from fixtures. |
| 7 timeouts, retries, Jobs | n/a for new code; Generate and Export keep their existing Job polling. |
| 8 logs | No new logging; no `console.log`. |
| 9 humans decide | Suggestions still need Insert / Discard; Conflicts on the Checklist need a person to pick a value or leave it; nothing is auto-resolved. |

## Libraries
None new. `next/font/google` is part of Next.js. Considered shadcn/ui (ADR-0003 default) but we need only six tiny components; copying shadcn in can replace them later without screen changes.

## Tasks
- [x] 1. Tokens, font and `components/ui` (Button, Badge, Card, Stepper, StageBar, AppHeader) (test: Vitest for step statuses, claim badge labels, initials; build passes)
- [x] 2. `lib/projects` types, demo fixtures and `stages.ts` (test: stage from version state, stage-bar segments, filters, next-step sentence; `demo-data.test.ts` checks the fixtures' references)
- [x] 3. `source.ts`: real documents + coverage mapped to projects, demo merge behind the flag (test: mapping with fake `api`; demo off shows no fixtures)
- [x] 4. Projects list page p1 (test: Playwright opens `/projects` and sees a real document and the resume card; `format.test.ts` for "Updated" and open-item counts). **`projects-list.e2e.ts` written but not yet run: no database on the build machine.**
- [x] 5. Project overview p2 and shared step layout with stepper and footer (test: Playwright opens a real project and sees the versions timeline; Vitest for `stepHref`, `formatDeadline`, `overviewStats`). **`project-overview.e2e.ts` written but not yet run: no database on the build machine.**
- [x] 6. Brief p3 and Template p4 on demo data (test: Vitest for the form's required fields and file checks (`brief.test.ts`); the next step after the template, look labels and allowed looks (`templates.test.ts`))
- [x] 7. `requirements.ts` (edit, split, merge, not applicable, move, keep-original) and Requirements p5 (test: Vitest for each action, plus add, rename group, keep as is, grouping, summary and the footer hint)
- [x] 8. Evidence p6 (test: Vitest for the summary counts from rows; state labels are the exact names; source counts; `demo-data.test.ts` checks every drafted requirement has a row and the counts match the overview)
- [x] 9. Checklist p7 (test: Vitest for "N open items will show in the draft"; inputs start empty; a Gap is never resolved; a Conflict needs one of the sources' values; given values need a source note)
- [x] 10. Draft editor relayout p8: three columns, right tabs, top bar, stepper (test: existing `generate-flow`, `review-flow`, `suggest-flow` e2e still pass; Vitest for `stepPath`). **The three e2e flows have not been run after the relayout: no database on the build machine. Run them before merging.**
- [x] 11. Redirects from `/` and `/documents`, `guided-flow.e2e.ts`, codemap and glossary (test: the new e2e). **`guided-flow.e2e.ts` written but not yet run: no database on the build machine.**

## Test plan
- Automated: Vitest for every function in `lib/projects`; the three existing Playwright flows plus `guided-flow.e2e.ts`; `verify` skill.
- Manual: with the API running and seeded, log in as the Alpha author; walk p1 → p8 and compare each screen with the mockup PDF side by side; check keyboard focus on the stepper, tabs and requirement actions; turn `NEXT_PUBLIC_DEMO_DATA` off and check only real documents show.

## Risks and open questions
- The editor relayout (task 10) is unverified end to end until `generate-flow`, `review-flow` and `suggest-flow` run. If one fails, the likely cause is layout (an element off-screen or covered), not logic.
- Follow-up, not in this plan: restyle the editor panels' insides (Generate, Suggest, Inputs, Comments, History, Export) and split `version-editor.tsx` below ~200 lines.
- **Demo data could be mistaken for working features at the professor demo.** Mitigation: the "Demo data" label on every fixture-backed screen. Open: should the label be hidden for the demo? (Recommend no.)
- `next/font/google` downloads the font at build time; if CI has no network the build fails. Task 1: the local build downloads it fine, and `--font-sans` falls back to system fonts in the browser. If CI fails, switch to `next/font/local`.
- Relayouting the 417-line editor may break the e2e selectors. They use roles and `data-testid`, so keep those unchanged.
- The p1 table needs "Updated" times and owners ("Mine"); `DocumentOut` has neither. On real rows, show the latest version state only, until the API adds them (later plan).
- Owner is still to fill in.

## Changes during build
<!-- Only after approval: date, what changed, why. -->
- 2026-12-10 · Branch is stacked on `feat/m10-suggestions`, not cut from `dev`. Why: `dev` is 16 commits behind and lacks the coverage route, generate panel and suggestion box that tasks 3, 8 and 10 use. Rebase onto `dev` once M10 merges.
- 2026-12-10 · Task 1 tests cover the components' logic as pure functions (`steps.ts`, `badge-tones.ts`, `initials.ts`), not rendered components. Why: `web/` has no Testing Library or jsdom, and adding them is a new dependency the plan doesn't list.
- 2026-12-10 · A returned version maps to stage Draft, not Review. Why: the mockup's stage bar for "Returned · v1" stops at Draft, and the author edits it into a new version there.
- 2026-12-10 · The demo Beta tender follows `seed/requirements/beta-rfp-2026-21.json` (managed IT support) and the fake sources' titles, not the mockup's "customer support platform". Why: the demo screens and real generation then tell one story. Clause numbers, the split, the unclear item and the not-drafted rows are added in the mockup's pattern.
- 2026-12-10 · A real project's open items: inputs come from the latest version (shortcodes with no supplied value); conflicts and gaps come from coverage **only when it was generated for that same version**; a returned version's reviewer and comment count come from its open comments. `updatedAt` and history dates are null, because the API doesn't return them; real projects are never shown as finished, because exports aren't recorded. Why: show only what the API actually knows.
- 2026-12-10 · `lib/projects` uses relative imports, not `@/`. Why: Vitest has no alias config, and the other `lib` files are already relative.
- 2026-12-10 · Pages are client components that load through `lib/api` in the browser, not server components. Why: the session cookie belongs to the API's origin; every existing page works this way.
- 2026-12-10 · Task 4's Playwright test is its own file, `projects-list.e2e.ts`; `guided-flow.e2e.ts` (task 11) covers the demo walk-through. Why: one flow per file, as with the existing e2e tests.
- 2026-12-10 · No `[projectId]/layout.tsx`: a `useProject` hook loads the project and each step page renders `StepFrame`. Why: a layout can't hand the loaded project to its pages without a context, and the frame needs per-step props (Back link, hint, main action) anyway.
- 2026-12-10 · Overview differences from p2: one stage badge ("Draft · v2") instead of two; the count cards are Requirements, **Requirements checked** (coverage counts requirements, not claims) and Sources used (only when known, so demo only); no "Send for review anyway" button, as submitting stays in the editor, which checks the head. Why: show only what the API knows, and keep one place that submits.
- 2026-12-10 · Template step shows the repo's real outlines and looks (`templates/_outlines/alpha-tender`, `starter-proposal`; looks `alpha-tender@v1`, `starter@v1`), not the mockup's "Alpha v1 / Alpha Compact v1" and section list. `Project.look` became `Project.templateRef`; demo proposals use `starter@v1`, since `alpha-tender@v1` is for tenders only. Why: the screen should show what Quorum actually drafts with.
- 2026-12-10 · Brief: the RFP file is optional (a proposal has none) and only its name and size are read; Continue goes to the demo Beta tender's Template step, since nothing is saved. With demo data off, the Brief page points to the documents form instead. Why: no projects backend; rule 6.
- 2026-12-10 · Requirements: a person can also add a requirement ("Added N", no RFP source, so `Requirement.source` is nullable), undo "Not applicable" ("It applies after all"), and merge only within the same group. Merged clauses read "4.2(a) + 4.2(b)". "Show original" lists the first extraction read-only. Why: each correction needs a way back, and a merge across groups would silently move one requirement.
- 2026-12-10 · Evidence: the demo has a row for all 15 drafted requirements (it had 7), so its counts match the overview's coverage; a test keeps them in step. Each source's use count is computed from the rows instead of stored. The summary has five figures (Supported, Partial, Conflict, Gap, Missing input), not the mockup's four, since rule 4's inputs are their own state. Rows needing a person come first; "Show all" shows the rest. Why: one set of numbers across screens; exact state names.
- 2026-12-10 · Checklist: a Gap has no tick box (it can't be confirmed away, rule 3); a Conflict is a choice between the sources' values or "Leave it for the draft" (`ChecklistItem.choices`), never decided by Quorum (rule 9); one source note covers all given values and is required once any is given (rule 4). Open items = unconfirmed items + empty inputs. "Build the draft" goes to the project's overview, since nothing is generated on demo data. No "Show the other 21": the demo checklist has 6 items.
- 2026-12-10 · Editor relayout: the right column is stacked Versions / Inputs / Comments panels with a jump bar, not tabs; there is no Claims tab (Generate's coverage summary already shows claim states); the submit button keeps its label "Submit for review", not "Submit v2 for review"; the old "Documents" link is replaced by breadcrumbs (Projects / title / vN). Every test id, role and label the e2e flows use is unchanged. Only the layout, header and Save button are restyled; the panels' insides keep their old look. `version-editor.tsx` is still ~420 lines: its logic didn't move. Why: tabs would hide panels the e2e flows expect visible, and the flows can't be run here to prove a tab change safe; restyling ten panels is a separate, visible change.
- 2026-12-10 · Only `/` redirects to `/projects`; `/documents` stays, because its form is still the only way to create a real document and every e2e flow uses it. With demo data on, the projects list adds "Try the guided brief (demo)" next to "New project" (this settles the open question from task 6). Playwright's web server now starts with demo data on; the walk-through skips itself if it meets a reused server without it.
- 2026-12-10 · `web/.env.example` can't be edited by the agent (the `.env.*` deny rule). A person adds `NEXT_PUBLIC_DEMO_DATA=true` there.

## Handoff
- **State:** all 11 tasks built; 1–10 committed, 11 (redirect, walk-through e2e, codemap, glossary) not yet. **No e2e test has run on this branch** (six flows: generate, review, suggest, projects-list, project-overview, guided-flow). `projects-list.e2e.ts` and `project-overview.e2e.ts` have never run: start PostgreSQL (`docker compose up -d`), seed users, then `cd web && npx playwright test projects-list project-overview`.
- **Next steps:** start PostgreSQL (`docker compose up -d`), seed users (`cd api && uv run python -m app.auth.seed`), run all e2e (`cd web && npm run e2e`) and fix what fails; add `NEXT_PUBLIC_DEMO_DATA=true` to `web/.env.example`; then `verify`, `self-review`, `handoff`, `open-pr` (stacked on `feat/m10-suggestions`: rebase onto `dev` once M10 merges).
- **Watch out for:** `listProjects` makes 2–3 API calls per document (version, coverage, comments when returned); fine for the demo, a list route with these fields is the later fix. Rule 3 labels and rule 4 values differ from the mockups on purpose.
