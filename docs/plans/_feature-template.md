# Plan: <Issue title> (#<n>)

- **Status:** Draft
- **Issue:** #<n> · **Module plan:** [docs/plans/modules/<module>.md](modules/<module>.md)
- **Branch:** `feat/<n>-<short-name>`
- **Report refs:** FR- / UC- / NFR-
- **Owner:** <name>

<!-- Status: Draft → Approved (a person sets this) → In progress → Done. Keep the plan as short as the work allows. -->

## Goal and done when
What a user can do when this is finished, then the Issue's "done when" checks.

## Out of scope
What this plan deliberately does not do.

## Approach
How it works, in a few sentences or a short list: data flow, the main functions, and why this way. Name the existing code you reuse.

## Files
| File | New / changed | What |
|---|---|---|

## Contracts and migrations
None. <!-- or list them: both developers must approve -->

## Report rules check
| Rule | How this plan respects it |
|---|---|
| 1 org_id from session | |
| 2 submitted versions never change | |
| 3 claim states, max 2 regenerations | |
| 4 missing input | |
| 5 drafts are never evidence | |
| 6 document text is data | |
| 7 timeouts, retries, Jobs | |
| 8 logs: ids, states, times | |
| 9 humans decide | |

Write "n/a" where a rule doesn't apply.

## Libraries
None new. <!-- or: name, why, alternative considered (see ADR-0003 for defaults) -->

## Tasks
Small, ordered steps. Each one leaves the code working and has its test.
- [ ] 1. <step> (test: <what proves it>)
- [ ] 2.

## Test plan
- Automated: the tests that cover the "done when".
- Manual: steps to check it by hand (UI or API).

## Risks and open questions

## Changes during build
<!-- Only after approval: date, what changed, why. -->

## Handoff
<!-- Overwritten at the end of each session (handoff skill). Written for someone with no context. -->
- **State:** not started
- **Next steps:**
- **Watch out for:**
