# Engineering process

How the team plans, builds, reviews and ships Quorum. Applies to everyone, including work done with Claude.

## 1. Planning: GitHub Issues + Project board

- **Every piece of work is an Issue** before anyone codes it. Title says the outcome ("Version history screen"), body has *what*, *done when*, and the report refs (FR, UC, NFR).
- **One Project board** (GitHub Projects) with columns: Backlog → Ready → In progress → In review → Done.
- **Labels:** `module:documentation`, `module:meeting`, `module:memory`, `type:feature`, `type:bug`, `type:chore`, `type:docs`, `priority:must/should/could` (report MoSCoW).
- **Milestones** = the phases in `documentation-two-person-split.md` (Phase 0, 1, 2, 3, 4). A milestone closes at its sync point.
- **Assignee** = the one person who owns it. Nobody starts an Issue assigned to someone else without asking.

## 2. Weekly rhythm

| When | What | Length |
|---|---|---|
| Monday | Planning: pick Issues for the week, move to Ready | 20 min |
| Daily | Async stand-up in the team chat: done / doing / blocked | 2 lines |
| End of phase | Sync point: replace stubs, run the "done when" test, demo to each other | 1 hour |
| Friday | Short retro: one thing to keep, one to change | 10 min |
| Every 2 weeks | Update to supervisor (what works, demo link, risks) | email |

## 3. Branches and commits

- `main` is always working and deployable. Nobody pushes to it directly.
- Branch per Issue: `feat/12-version-history`, `fix/31-stale-tab`, `chore/…`, `docs/…` (number = Issue).
- **Conventional Commits**: `feat: add version compare route`, `fix: refuse save on stale version`, `docs:`, `test:`, `chore:`, `refactor:`. Breaking a shared contract: `feat!:` and say so in the PR.
- Keep branches under 2 days of work. Rebase or merge `main` in before opening the PR.

## 4. Pull requests

- Open a PR as soon as there is something to look at (Draft PR is fine). Link the Issue (`Closes #12`).
- Fill the PR template: what changed, how it was tested, screenshots for UI, AI use.
- **One approval from the other person** and **green CI** before merge. Squash-merge, so `main` has one commit per Issue.
- Review within one working day. The reviewer checks: does it do what the Issue says, are there tests, any secrets or real data, does it follow the report rules (G-1 to G-22 in the module plan).
- Changes to `contracts/`, database migrations, CI, or `CLAUDE.md` need both people (CODEOWNERS enforces this).

## 5. Definition of Done

An Issue is Done only when all are true:
- [ ] Code merged to `main` through a reviewed PR with green CI
- [ ] Tests added for the new behaviour (API: pytest; web: at least the main path)
- [ ] The Issue's "done when" was checked by someone other than the author
- [ ] Docs updated if behaviour, setup or a decision changed (README, `docs/`, an ADR)
- [ ] No secrets, no real client data, no debug leftovers
- [ ] Works from a clean checkout following the README

## 6. Environments and releases

| Environment | Runs from | Data | Who uses it |
|---|---|---|---|
| Local | your branch | synthetic seed data, `USE_FAKES=true` by default | developer |
| Staging | every merge to `main` (CD) | synthetic demo data only | team, supervisor |
| Demo | a tagged release | frozen demo data | professor demo |

- **Versioning:** SemVer tags `v0.1.0`, `v0.2.0`… one per phase. The release notes list closed Issues (GitHub generates them).
- **Demo freeze:** 48 hours before a demo, only bug fixes merge. The demo runs from a tag, never from a moving `main`.

## 7. Documentation rules

- `README.md`: what it is and how to run it in under 10 minutes.
- `docs/architecture.md`: components and data flow (kept in step with the report).
- `docs/adr/`: one Architecture Decision Record per significant choice (stack, a library, a scope change like Fireflies). Short: context, decision, consequences.
- API docs come from FastAPI (`/docs`); don't hand-write them.
- Anything that changes the report's design is also logged for the FYP-2 report (ADR + label `report-impact`).

## 8. Definition of Ready (before an Issue moves to Ready)

- Outcome and "done when" are written.
- Dependencies are known (needs contract X / stub Y).
- Small enough for 2 days; otherwise split.
