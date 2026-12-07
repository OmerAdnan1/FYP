# Setup checklist (week 0)

Everything to set up **before** feature work, so nobody hits avoidable problems later. About 2 days, the whole team together. Tick items in a PR as they're done.

## Team and repo
1. [ ] Shared team email + password manager ([Accounts](ACCOUNTS-AND-ACCESS.md) #1, #2), 2FA on
2. [ ] Apply for the GitHub Student Developer Pack (each member)
3. [x] Every member has **Write** access (OmerAdnan1 owner; SyedSaadAsif, KhazinAwan). The repo stays **public**: on the free GitHub plan, branch protection only works on public repos
4. [x] CODEOWNERS filled in (OmerAdnan1, SyedSaadAsif, KhazinAwan) · [ ] account names in `docs/ACCOUNTS-AND-ACCESS.md`
5. [x] Branches: `dev` is the default branch; `main` gets releases only ([process §3](ENGINEERING-PROCESS.md#3-branches-and-commits))
6. [~] Branch protection on `dev`: PR required, 1 code-owner approval, checks `secrets` and `plan`, no force-push. **After Issue #6 merges, add the `python` and `web` checks.** Protect `main` the same way when it's created at the first release
7. [x] Merge settings: squash merge for PRs into `dev`, with the commit message set to "Pull request title and description"; allow merge commits for the `dev` → `main` release PR; delete branches after merge
8. [ ] Security: Settings → Advanced Security → turn on secret scanning, push protection, Dependabot alerts and private vulnerability reporting (free on public repos). `SECURITY.md` relies on these
9. [~] Labels done (including `no-plan` and `report-impact`). Still to do: Project board and milestones Phase 0-4 ([process §1](ENGINEERING-PROCESS.md#1-planning-github-issues--project-board))

## Accounts and keys
10. [ ] LLM provider team account, spend limit and alert, one key per developer (Accounts #5)
11. [ ] Each member: AI privacy settings ([AI policy §5](AI-USAGE-POLICY.md#5-privacy-settings-each-member-once)), `pre-commit install`

## Each member's AI tools
12. [ ] Read [`docs/context/agent-setup.md`](context/agent-setup.md): Claude Code and Codex both work from the repo files; approve the `context7` MCP server when Claude Code asks
13. [ ] Optional personal add-ons from that page (not committed to the repo)

## First code
14. [ ] Accept or change ADR-0001, ADR-0002 and ADR-0003
15. [ ] Write the module plans (`docs/plans/modules/`), the whole team approves, then create the Phase 0 Issues from their "Phases and Issues" tables
16. [~] App skeleton PR (Issue #6) so CI goes green
17. [ ] Hosting: pick it and write an ADR. A public HTTPS backend is needed for Fireflies webhooks

## CI and CD
- **CI** (`ci.yml`, every PR and every push to `dev` and `main`): `python` (ruff, migrations apply and match the models, pytest against a real PostgreSQL), `web` (ESLint, prettier, typecheck, build), `secrets` (gitleaks). Runs with `USE_FAKES=true`, so CI never spends money on model calls.
- **Plan check** (`plan-check.yml`, every PR): the body links an approved plan, or the PR has `no-plan`.
- **CD** (`cd.yml`, every merge to `main` and every `v*` tag): builds API and web Docker images to GitHub's container registry, then triggers the staging deploy once a `STAGING_DEPLOY_HOOK` secret exists. Add it after `api/Dockerfile` and `web/Dockerfile` exist (they come with the hosting ADR); before that the image build fails. Nothing triggers CD until `main` exists.
- **Dependabot** (`dependabot.yml`): each week, one grouped PR of minor and patch updates per ecosystem (GitHub Actions, Python, web) and a separate PR for each major update, all labelled `no-plan`. Merge the grouped PRs when CI is green; a major update may need code changes, so check its release notes first.
