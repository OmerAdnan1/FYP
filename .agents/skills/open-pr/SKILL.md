---
name: open-pr
description: Open a draft pull request into dev that follows the PR template, links the plan and the Issue, and reports real test results. Use when the user asks to open, create or update a PR for the current branch.
---

# Open a PR

## Before
1. Branch is a feature branch (never `main` or `dev`) and is up to date with `dev` (`git fetch && git merge origin/dev` or rebase if the user prefers).
2. `verify` was run in this session, after the last code change, and is READY. If not, run it first.
3. Find the plan (`docs/plans/<issue>-*.md`). Every task is ticked and Status is `Done` (or `In progress` for an early draft PR). No plan: the PR is only allowed with the `no-plan` label (small fixes, docs, chores). Ask the user if that applies.
4. Ask before pushing: `git push -u origin <branch>`.

## Body
Follow `.github/pull_request_template.md` exactly:
- **What and why**: two or three sentences. `Closes #<n>`.
- **Plan**: `Plan: docs/plans/<file>.md` (the Plan check workflow looks for this exact form).
- **How it was tested**: the commands you actually ran and their results, plus manual steps. Screenshots for UI changes: ask the user to attach them.
- **Checklist**: tick only what is true.
- **AI use**: say which tool and how much ("Mostly generated with Claude Code" or "Assisted by Codex"). Leave "What I checked myself:" for the author to fill in; never fill it in for them.
- No "Generated with" footer and no co-author lines.

## Create
Show the title and body to the user, then:
```bash
gh pr create --draft --base dev --title "feat: <outcome> (#<n>)" --body-file <file>
```
Title uses Conventional Commits, because the squash-merge commit takes the PR title.

## Never
Merge a PR, approve it, push to `main` or `dev`, or mark it ready for review without the user saying so.
