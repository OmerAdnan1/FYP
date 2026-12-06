# Plans

Every module and every feature is planned here **before** code is written. A plan is short, reviewed by a person, and linked from the PR that builds it. It also carries the latest Handoff notes, so any developer or AI agent can pick the work up.

## Two kinds

| Kind | File | When | Approved by |
|---|---|---|---|
| Module plan | `modules/<module>.md` from [`_module-template.md`](_module-template.md) | Before starting Memory, Documentation, Meeting or any area that spans several Issues | Both developers |
| Feature plan | `<issue>-<short-name>.md` from [`_feature-template.md`](_feature-template.md), e.g. `12-version-history.md` | Before coding any `type:feature` Issue, anything over ~50 lines, any change to `contracts/` or migrations | The Issue owner; both developers if it touches `contracts/` or migrations |

Small fixes, docs and chores don't need a plan: give the PR the `no-plan` label.

## Lifecycle

`Draft` → `Approved` → `In progress` → `Done`

1. Write the plan (`make-plan` skill, or by hand from the template). Status `Draft`.
2. Commit it as the first commit on the feature branch (`docs: plan for #12 version history`) and open a **Draft PR** so the other developer can comment on the plan before any code exists.
3. A person changes the status to `Approved`. AI agents never approve their own plan.
4. Build (`implement-plan`). Tick tasks as they're done. If the approach changes, write it under "Changes during build" first.
5. When every task is ticked and checks pass, set `Done` in the same PR. The plan merges with the code it describes.

## The PR link

The PR body must contain `Plan: docs/plans/<file>.md`. The **Plan check** workflow fails the PR if the link is missing, the file isn't in the branch, or the plan is still `Draft`.
