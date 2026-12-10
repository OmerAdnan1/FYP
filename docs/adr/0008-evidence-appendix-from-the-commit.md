# ADR-0008: Evidence appendix built by a Lua filter from the commit

- **Status:** Proposed
- **Date:** 2026-12-09
- **Deciders:** team
- **Report impact:** Ch5 export (evidence shown to reviewers and clients)

## Context
The spec asks exports to end with the evidence behind each claim. Claims live in `claims/<key>.json` in the document's commit (contract 4.5), including a snapshot of each evidence quote, source title and location. Two design questions: where the appendix text is produced, and whether rendering may call Memory.

## Decision
A Lua filter, `evidence.lua`, in the shared `quorum` extension reads `claims/*.json` from the render folder and appends an unnumbered "Evidence" section made only of Pandoc elements (`Header`, `Para`, `Str`, `BulletList`). Quorum's `_quarto.yml` switches it on. Rendering never calls Memory or M5: everything comes from the commit, so the render cache stays correct.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| Lua filter from the commit (chosen) | Same safe pattern as `input`; text can't become markup; one place for both formats; cache-safe | Lua is a second language in the codebase (already used) |
| Python writes `appendix.qmd` Markdown before render | Python only | Claim text would be parsed as Markdown: a quote with `{{<`, `#`, `[]` or `:::` could change the document (rule 6) |
| Query Memory at render time for fresh evidence | Latest sources | Breaks the cache (same commit, different output); evidence could change after approval; couples M3 to M4 |
| No appendix; evidence only in the app | Nothing to build | Exported PDF can't show why a claim is supported |

## Consequences
- Depends on the team approving the claims shape in `contracts/` (Claim, ClaimState); the filter ignores unknown fields.
- A broken claims file shows a visible sentence instead of failing the export or hiding the problem.
- Tests include a quote containing Typst/Markdown syntax that must appear as literal text.
