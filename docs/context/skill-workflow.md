# Skill workflow (Claude Code)

Which skill runs at each step, now that the four team skill packs are installed (see `agent-setup.md`, "Team skill packs"). Decided by Omer on 2026-12-10:

- **Use the pack skill when one exists.** Our own skill runs only where no pack covers the step (`verify`, `update-context` for codemap and lessons, `engine-eval`).
- **One skill per job.** Never run two skills that do the same thing (for example Matt's `code-review` and our `self-review`, or two security passes). Our security checklist goes into the one review instead.
- **Team rules stay on top** (list at the end). They come from `AGENTS.md` and apply whichever skill is running.

**Use full names** (`mattpocock-skills:tdd`, `pstack:babysit`), also when a pack skill mentions another one by its short name. Plain `tdd` and `handoff` are our own skills, and plain `code-review` is Claude Code's built-in one.

Codex and other agents don't have these plugins. They keep using `AGENTS.md` and `.agents/skills/` as before.

## The steps

| # | Step | Skill (pack) | Team rule on top |
|---|---|---|---|
| 1 | Pick up work | The session briefing (branch, plan, Handoff) and `gh issue view <n>`. `recall` (pstack) only when those aren't enough: it starts several subagents | Work starts from a GitHub Issue. No Issue: create one (Matt's skills know the tracker from `docs/agents/issue-tracker.md`) |
| 2 | Sharpen the idea | **You type** `/mattpocock-skills:grill-with-docs`: interview that also updates the glossary and ADRs | Glossary is `docs/context/glossary.md`, ADRs are `docs/adr/` (see `docs/agents/domain.md`) |
| 3 | Design | `architect` (pstack): types, signatures and module layout before code | Its output goes into the plan file, not chat or a local file. For small changes that follow an existing pattern, skip it |
| 4 | Write the plan | Save steps 2–3 as `docs/plans/<issue>-<name>.md` (module: `docs/plans/modules/<module>.md`) in the plan format from `.agents/skills/make-plan/SKILL.md`, `Status: Draft`. The Test plan names the seams (where the tests go). Then **stop** | Only a person sets `Status: Approved`. No code before that |
| 4b | Split a big module (optional) | **You type** `/mattpocock-skills:to-tickets`: one GitHub Issue per slice, with blocking links | The plan file stays the plan of record; tickets link to it |
| 5 | Build | **You type** `/mattpocock-skills:implement docs/plans/<plan>.md`. It runs `tdd` (Matt) task by task, then `code-review` (Matt) | Test first, always. Approving the plan also agrees its seams, so `tdd` doesn't ask again. Tick each task in the plan; record changes in "Changes during build". Every new route gets a cross-org test. Tests use fakes |
| 5b | Spike a design question | `prototype` (Matt) | Throwaway: never merged |
| 6 | Something is broken | `diagnosing-bugs` (Matt); CI failing on a PR: `fix-ci` (pstack) | Fix the code, not the test, unless the test is wrong |
| 7 | Review | `code-review` (Matt), once, already called by `implement`. Fixed point: `origin/dev` after `git fetch` (a local `dev` may be old). Spec: the plan file. Its Standards reviewer reads `AGENTS.md`, `docs/context/python.md` / `web.md` and **`.agents/skills/self-review/security.md`** (org isolation, prompt injection, uploads, logs) | No separate `self-review`, `security-reviewer` or gstack `review` on top. `interrogate` (pstack) only when you ask for it on a risky change. Fix rule breaches and missing or wrong requirements; take a "possible smell" only if the fix makes the code simpler, and list what was left |
| 8 | Checks | `verify` (ours: same checks as CI, no pack skill knows our CI), after the last review fix | Never say it passes unless you ran it on the final code |
| 9 | Open the PR | `pr` (Matt) writes the summary, evidence and merge danger **inside** `.github/pull_request_template.md` ("What and why", "How it was tested"), not instead of it; open it as a **Draft** into `dev` with `gh pr create --draft` | Keep the template's `Closes #`, `Plan: docs/plans/...` (CI checks it), checklist and "AI use" line. No AI co-author lines |
| 10 | Watch the PR | `babysit` (pstack): fixes CI, answers easy review comments, stops at "ready" | Merge conflicts: merge `dev` into the branch (`fix-merge-conflicts`), never rebase plus force-push. It stops at "ready": **you merge** |
| 11 | Stop for the day | **You type** `/mattpocock-skills:handoff`; Claude then copies its key points into the plan's `## Handoff` section and commits | The plan's Handoff is what the session hook, teammates and Codex read; the temp file is only yours |
| 12 | Keep context true | `update-context` (ours) for `codemap.md` and `lessons.md` | Glossary and ADRs are already handled in step 2 |
| 13 | Web QA | `qa` (gstack, needs Bun and `/gstack:gstack-setup`) | |
| 14 | Weekly summary | `what-did-i-get-done` (pstack) | |
| — | AI engine quality | `engine-eval` (ours) | Synthetic Alpha/Beta data only |

The Karpathy guidelines (think first, simplest code, surgical changes) are a skill too: they load when Claude writes or reviews code, and match `AGENTS.md` "Writing code", which is always loaded.

**Skills only you can start.** Matt marks `grill-with-docs`, `implement`, `handoff` and `to-tickets` as user-only, so Claude can't run them itself. At those steps Claude tells you the exact command to type. Two of them only start other skills, so you can also just ask in your own words: "grill me on this" runs `grilling` and `domain-modeling` (step 2), and "build the approved plan" runs `tdd`, then `code-review` (steps 5 and 7).

**Other plugins in the team set:** `supabase` (Supabase and Postgres best practices: use it for migrations and anything touching the database) and `frontend-design` (for `web/`; `styling.md` wins on colours, type and components).

## When the packs disagree

The packs were written separately. Order: team rules (below), then this file, then the skill that is running, then general principles (Karpathy, pstack `principle-*`).

| Question | The packs say | Here |
|---|---|---|
| Ask or go ahead? | Karpathy: if unsure, stop and ask. pstack: never block on the human | Look up facts yourself. Inside an approved plan, make small reversible choices and mention them. Stop and ask when the plan is wrong, or for approvals and anything hard to undo |
| Is a test needed? | Matt: test first. pstack `tdd`: skip it when it isn't cheap | Test first |
| When to refactor? | Matt: at review, not while building. pstack `architect`: redesign when workarounds repeat | At review. If the design itself is wrong, the plan is wrong: stop |
| How many reviews? | Matt, pstack and gstack each bring their own | One: step 7 |
| Extra subagents? | pstack starts many | Only those the step's skill needs. `arena` runs only as part of `interrogate`, or when you ask |

## Our skills that Claude no longer runs

Claude can't start these by itself (`disable-model-invocation` in `.claude/skills/`), but you can still type them: `make-plan` (only its plan format is used), `implement-plan`, `tdd`, `self-review`, `fix-build`, `adr`, `handoff` (only the copy into the plan), `open-pr`. The `code-reviewer` and `security-reviewer` subagents are a fallback for when the packs aren't installed. The skills stay in `.agents/skills/` for Codex.

## Pack skills we don't use

The pstack ones that could start by themselves are blocked by `Skill(...)` deny rules in `.claude/settings.json`. `arena` and `poteto-mode` are not blocked, because `interrogate` and `recall` read parts of them.

On your machine, keep gstack to `qa`, `careful`, `freeze` and `unfreeze` (see `skill-packs-setup.md`, B4).

| Skill | Why |
|---|---|
| gstack `ship` | Bumps VERSION and CHANGELOG, merges the base and opens a non-draft PR. Omer: don't use |
| gstack `land-and-deploy`, `captain`; pstack poteto-mode `shipping` / `autopilot` playbooks | They merge PRs. Only a person merges (hook and deny rule block it) |
| gstack `canary`, `setup-deploy` | Deployment; the demo has none |
| pstack `make-pr-easy-to-review` | Rewrites commit history (needs force-push, blocked); Matt's `pr` covers the description |
| gstack `office-hours`, `autoplan`, `plan-ceo-review`, `plan-eng-review`, `review`; Matt `to-spec` | Same job as steps 2–4 and 7, and the planners save outside `docs/plans/` |
| pstack `poteto-mode` (startup hook off), `tdd`, `thermos` / `thermo-nuclear-review`, `arena`, `swarm` | A second workflow, the "test when practical" rule we rejected, or extra multi-agent reviews that repeat step 7 |
| pstack `principle-never-block-on-the-human` | Says to go ahead without asking; plans here wait for a person |
| Anthropic `code-review`, `code-simplifier` plugins; Matt from `claude-plugins-official` | Same jobs as Matt's `code-review`, pstack `deslop` and the pinned Matt copy |
| Matt `wayfinder`, `triage` | Only for very large work or outside contributors; not needed yet |

## Team rules that apply to every skill

1. Plans live in `docs/plans/` in the repo, never only in chat, `~/.gstack` or a temp folder. A person approves them.
2. Handoffs end up in the plan's `## Handoff` section.
3. Never merge, push to `main`/`dev`, force-push or skip hooks. Only a person merges.
4. No AI co-author or "generated with" lines in commits or PRs (gstack `document-generate` adds one: remove it). AI use goes in the PR's "AI use" line.
5. No VERSION or CHANGELOG files.
6. Never read `.env` or print secrets; synthetic Alpha/Beta data only.
7. The report rules in `AGENTS.md` (org_id, immutable versions, claim states, and the rest) are never traded away for a shorter change.
