# Setup checklist (week 0)

Everything to set up **before** feature work, so nobody hits avoidable problems later. About 2 days, both together. Tick items in a PR as they're done.

## Team and repo
1. [ ] Shared team email + password manager ([Accounts](ACCOUNTS-AND-ACCESS.md) #1, #2), 2FA on
2. [ ] Apply for the GitHub Student Developer Pack (both)
3. [ ] Repo is **private**, and every member has **Write** access (or both are owners of a GitHub organization)
4. [ ] Fill the placeholders: `@person-a`/`@person-b` in `.github/CODEOWNERS`, account names in `docs/ACCOUNTS-AND-ACCESS.md`
5. [ ] Branches: `dev` is the default branch; `main` gets releases only ([process §3](ENGINEERING-PROCESS.md#3-branches-and-commits))
6. [ ] Branch protection on **both** `main` and `dev`: PR required, 1 approval, CI green (`api`, `web`, `secrets`, `plan`), CODEOWNERS review, no force-push
7. [ ] Merge settings: squash merge for PRs into `dev`, with the commit message set to "Pull request title and description"; allow merge commits for the `dev` → `main` release PR; delete branches after merge
8. [ ] Security: secret scanning + push protection + Dependabot alerts on
9. [ ] Project board, labels (including `no-plan` and `report-impact`), milestones Phase 0-4 ([process §1](ENGINEERING-PROCESS.md#1-planning-github-issues--project-board))

## Accounts and keys
10. [ ] LLM provider team account, spend limit and alert, one key per developer (Accounts #5)
11. [ ] Each member: AI privacy settings ([AI policy §5](AI-USAGE-POLICY.md#5-privacy-settings-each-member-once)), `pre-commit install`

## Each member's AI tools
12. [ ] Read [`docs/context/agent-setup.md`](context/agent-setup.md): Claude Code and Codex both work from the repo files; approve the `context7` MCP server when Claude Code asks
13. [ ] Optional personal add-ons from that page (not committed to the repo)

## First code
14. [ ] Accept or change ADR-0001, ADR-0002 and ADR-0003
15. [ ] Write the module plans (`docs/plans/modules/`), both approve, then create the Phase 0 Issues from their "Phases and Issues" tables
16. [ ] App skeleton PR (`api/`, `web/`, `docker-compose.yml`) so CI goes green
17. [ ] Hosting: pick it and write an ADR. A public HTTPS backend is needed for Fireflies webhooks

## CI and CD
- **CI** (`ci.yml`, every PR and every push to `dev` and `main`): API lint (ruff), migrations apply, pytest against a real PostgreSQL; web lint, type check, build; secret scan (gitleaks). Runs with `USE_FAKES=true`, so CI never spends money on model calls.
- **Plan check** (`plan-check.yml`, every PR): the body links an approved plan, or the PR has `no-plan`.
- **CD** (`cd.yml`, every merge to `main` and every `v*` tag): builds API and web Docker images to GitHub's container registry, then triggers the staging deploy once a `STAGING_DEPLOY_HOOK` secret exists. Add it after `api/Dockerfile` and `web/Dockerfile` exist; before that the image build fails.
