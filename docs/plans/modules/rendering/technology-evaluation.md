# Technology evaluation

Rule from ADR-0003: no new dependency without a reason and an alternative considered. **This plan adds no new Python or web package.** It adds one container image (for the Docker runner) and uses tools already installed.

## Comparison

| Tool | Purpose | Pros | Cons | Performance notes | License | Recommendation |
|---|---|---|---|---|---|---|
| Quarto 1.11.9 (pinned) | DOCX + PDF from one `.qmd` | Already built in; shortcodes, includes, cross-refs, brand; offline | Big install; process tree per render | Measured 1.1 s DOCX / 1.7 s PDF (seed), ~5 s at 120 sections, ~158 MB | MIT | **Keep** |
| Bundled Pandoc 3.10 | Format check AST + DOCX writer | Same parser as the renderer | Must be located inside Quarto's install | — | GPL-2.0+ | **Use the bundled one only** (fix F1) |
| System Pandoc | — | Often already installed | Version drift: 3.1.3 failed 4 of our tests | — | GPL-2.0+ | **Avoid** |
| Typst 0.15.1 (bundled) | PDF engine | Fast, safe by design (root-only file access), readable templates | `@preview` packages need network | Part of PDF time above | Apache-2.0 | **Keep**; vendor any package |
| LaTeX | PDF | Mature | Large, slow, hard templates | — | various | Avoid (ADR-0004) |
| Gotenberg | DOCX/HTML → PDF service | MIT, stateless, Docker | Second pipeline, LibreOffice fidelity, ~1 GB image | Not measured | MIT | Avoid; fallback only |
| Carbone CE | Template-merge | Fast merges | Merge model, CCL licence, LibreOffice | — | CCL | Avoid |
| docxtpl | Word template-merge | Simple | Word only | — | LGPL-2.1 | Avoid |
| WeasyPrint | HTML/CSS → PDF | Python, CSS paged media | Second pipeline; untrusted HTML warning | — | BSD | Avoid |
| Docker Engine / Desktop | Render isolation runner | Standard flags give no network, caps, limits; works on Windows | Container start per render; Desktop must be running | Container start not measured: spike R3-S2 | Apache-2.0 (Engine) | **Adopt** as opt-in runner |
| Sidecar renderer service | Isolation without Docker socket | Faster, cleaner for hosting | Extra HTTP service | — | — | Future |
| PostgreSQL Job table | Queue | Built, tested | Polling (2 s) | 2 s worst-case pickup | PostgreSQL | **Keep** (ADR-0001) |
| Celery/Redis | Queue | Popular | Broker forbidden by ADR-0001 | — | BSD | Avoid |
| Local disk `RENDER_DIR` | Output store | Built, simple | Not shared across machines | — | — | **Keep**; add retention |
| S3 / object store | Output store | Shared, durable | New dependency, account | — | — | Avoid for the demo |
| stdlib `zipfile`, magic bytes | Output validation | No dependency | Shallow check | ms | PSF | **Adopt** |
| pypdf / pikepdf | Deep PDF validation, page count | Rich | New dependency | — | BSD / MPL | Avoid (not needed) |
| stdlib `logging` + `render_outputs` columns | Observability | Built pattern | No dashboards | — | — | **Adopt** (`duration_ms`, `renderer_version`) |
| Prometheus/OpenTelemetry | Metrics/tracing | Standard | Overkill for one worker | — | Apache-2.0 | Avoid |
| pytest + fakes + real Quarto in CI | Tests | Built | Render tests ~25 s | Measured 26 s for export+jobs suites | MIT | **Keep** |
| Playwright | E2E export click | Built (`web/e2e/`) | Needs API + worker running | — | Apache-2.0 | **Keep**; add export step |
| Quarto HTML for exact preview | Section preview | Same Lua shortcodes as export | Startup cost ~1 s per save; HTML must be sandboxed | To measure in R3-S1 | MIT | **Spike first** |
| Pandoc-only HTML for preview | Section preview | Faster than Quarto | Quarto shortcodes (`gap`, `input`) don't run → not "exact" | — | GPL-2.0+ | Avoid |
| PDF page-image preview | Section preview | Truly exact | Needs rasteriser (new dep), slow | — | — | Avoid |

## Shortlisted choices and why

1. **Keep Quarto as the single engine.** It is built, tested and offline. Every alternative is either a second pipeline (Gotenberg, WeasyPrint), a different model (template-merge) or a paid processor.
2. **One Pandoc.** The format check and the renderer must parse with the same binary, or the save gate lies about what will render (F1, measured).
3. **Runner abstraction with two runners: `local` (subprocess, default in dev and CI) and `docker` (isolated, used for the demo).** Gives D2-4's guarantee without making every developer run Docker for every test (ADR-0007).
4. **No new Python packages.** Output checks use `zipfile` and magic bytes; process-group kill uses `os`/`signal` (POSIX) and `taskkill /T` or job objects on Windows via `subprocess` flags (see contract execution section).
5. **Evidence appendix as a Lua filter** in the existing extension, reading `claims/*.json` from the commit, building Pandoc elements only (same pattern as `input`). No Python-generated Markdown, so claim text can never become markup (ADR-0008).
