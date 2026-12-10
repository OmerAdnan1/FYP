# ADR-0006: One Pandoc for the format check and the renderer

- **Status:** Proposed
- **Date:** 2026-12-09
- **Deciders:** team
- **Report impact:** none

## Context
The format check (`quorum_engine.format_check`) gates every save by parsing Markdown with Pandoc. The renderer runs Quarto, which uses its own bundled Pandoc. `find_pandoc()` picks a `pandoc` on PATH before Quarto's bundled one. On 2026-12-09, with a system Pandoc 3.1.3 on PATH and Quarto 1.11.9 (Pandoc 3.10), 4 tests failed: a valid table caption (`: Onboarding plan {#tbl-plan}`) was not recognised, so the save gate reported `@tbl-plan points to nothing`, and `template_build` could not find `<w:sectPr>` in the older default `reference.docx`. With the bundled Pandoc first, all 315 tests passed. A save gate that parses differently from the renderer can both reject valid documents and accept ones that render differently.

## Decision
Use Quarto's bundled Pandoc everywhere: `find_pandoc()` tries the configured `PANDOC_PATH`, then Quarto's bundled binary, and only then PATH (for machines without Quarto, where rendering is impossible anyway). CI checks that the format-check Pandoc version equals `quarto pandoc --version`.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| Bundled Pandoc first (chosen) | Check and render agree by construction; nothing new to install | Relies on Quarto's internal folder layout (already relied on today) |
| Pin a separate Pandoc version | Independent of Quarto | Two versions to keep equal by hand; the exact drift this ADR removes |
| Keep PATH first, document it | No code change | Every new laptop or CI image with distro Pandoc breaks silently |

## Consequences
The Quarto pin (1.11.9) now also pins the format-check parser. A Quarto upgrade must re-run the format-check tests, not only the render tests. `lessons.md` gains a line about Pandoc on PATH.
