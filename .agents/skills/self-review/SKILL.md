---
name: self-review
description: Review the current branch's changes against the plan, the report rules, security and readability, and report verified findings by severity. Use after finishing a plan's tasks, before opening a PR, or when asked to review a diff.
---

# Self-review

Review like the other developer will: does it do what the Issue and plan say, is it safe, and can a teammate read and change it? Report only findings you can point to a line for. Read the code to confirm each one before reporting it.

## 1. Gather
- Diff: `git diff dev...HEAD` and `git diff` (uncommitted).
- The plan for the branch (`docs/plans/<issue>-*.md`) and the Issue's "done when".
- For security-sensitive changes (auth, uploads, model prompts, org data, external calls), also go through [`security.md`](security.md).

## 2. Check

**CRITICAL** (must fix before PR)
- Breaks a report rule in `AGENTS.md` (org_id, version immutability, claim states, missing input, drafts as evidence, document text as instructions, timeouts and Jobs, log contents, auto-deciding).
- Security problems from `security.md`, secrets, real client data.
- Changes `contracts/` or migrations without the plan saying so.

**HIGH** (fix before PR)
- Bugs: wrong logic, unhandled error paths, race conditions in Jobs, missing `await`, off-by-one errors.
- Missing tests for new behaviour or for a fixed bug; tests that can't fail.
- Work the plan doesn't include, or plan tasks ticked but not done.

**MEDIUM** (fix unless there's a reason)
- Readability: unclear names, functions over ~40 lines, nesting deeper than 3, clever one-liners, comments that say *what* instead of *why*.
- Simplicity: an abstraction with one user, code that duplicates something in the repo or standard library, a new dependency not in ADR-0003 and not justified in the plan.
- Dead code: unused imports, variables, functions or files (`uv run ruff check --select F401,F841 .`; ESLint for web).
- Debug leftovers, `TODO` without an Issue.

**LOW**: naming nits and small consistency issues. Mention at most a few.

## 3. Report
```
## Review: <branch> against <plan file>
Verdict: READY / FIX FIRST

CRITICAL
- api/versions/service.py:42 · Updates a submitted version in place (rule 2). Create a new Draft with based_on instead.

HIGH
- ...

Checked and fine: <short list>
Not checked: <what you couldn't check, e.g. didn't run the web build>
```
If there are no findings at a level, leave it out. Don't pad the review.
