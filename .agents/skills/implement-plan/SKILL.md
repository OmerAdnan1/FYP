---
name: implement-plan
description: Build an approved plan from docs/plans task by task, test first, keeping the plan file up to date. Use when the user asks to start, continue or finish work on an Issue or module that has a plan.
---

# Implement a plan

## Before the first task
1. Find the plan: branch `feat/12-...` means `docs/plans/12-*.md`. No plan, or `Status: Draft`? Stop and offer `make-plan`.
2. Check the branch. Never work on `main` or `dev`. If needed, propose `feat/<issue>-<short-name>` and create it from `dev` once the user agrees.
3. Read the plan's Handoff section and "Changes during build"; continue from there.
4. Set `Status: In progress`.

## For each unticked task, in order
1. Re-read the task and the files it names.
2. Write the failing test first where there is behaviour to test (`tdd` skill).
3. Write the smallest clear code that passes, following the ladder in `AGENTS.md` and `docs/context/python.md` or `web.md`.
4. Run the tests for that area (and ruff or the linter).
5. Tick the task in the plan.
6. If the user asked you to commit, commit with a Conventional Commit message (`feat: add version compare route`). Otherwise suggest the message. No AI co-author or "generated with" trailers.

## When reality differs from the plan
Stop. Explain what's different and what you propose. After the user agrees, write it under "Changes during build" (date, what, why), then continue. Don't build things the plan doesn't list; note ideas under "Risks and open questions" instead.

## When every task is ticked
1. Run `verify`.
2. Run `self-review` (in Claude Code, the `code-reviewer` subagent; add `security-reviewer` if the change touches auth, uploads, model prompts or org data).
3. Fix the CRITICAL and HIGH findings, and MEDIUM ones unless there's a reason not to. Leave LOW ones: fixing every nit adds code nobody asked for. Tell the user what you left and why.
4. If you changed anything, run `verify` again: the earlier result no longer covers the code. Then run `handoff`.
5. Offer `open-pr`.
