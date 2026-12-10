# Research: requirements and ecosystem

Labels used throughout: **Fact** (seen in code, docs or a measurement), **Assumption** (believed, not verified), **Recommendation** (what we should do).

---

## 1. Requirements discovery

### 1.1 What exists today (Fact, from `dev` at c58b77b)

| Piece | Where | State |
|---|---|---|
| `render(files, to, stamp, template_files, extensions_dir, quarto) -> bytes` | `api/app/export/quarto.py` | Built. Temp folder, Quorum writes its own `_quarto.yml` (execution off, `quorum` filter, stamp), copies extension and template, runs `quarto render --no-execute`, 180 s timeout |
| `Stamp(state, version, sha)` | same | Built. Watermark text for draft / submitted / returned / superseded; none for approved |
| Render Job (`kind=render`, payload `{version_id, format}`) | `api/app/export/service.py` | Built. Cache check, template load and ownership check, render, write-then-rename file, `render_outputs` row |
| Cache key `(org_id, commit_sha, template_ref, format, state)` | `render_outputs` unique constraint | Built |
| Routes `POST /versions/{id}/render?format=`, `GET /render-outputs/{id}/file` | `api/app/export/routes.py` | Built, cross-org tested |
| Templates `templates/<name>/v<N>/` + `template_build` | `api/app/export/templates.py`, `template_build.py` | Built (`starter@v1`, `alpha-tender@v1`) |
| Quarto extension: `gap`, `input` shortcodes; `stamp.lua` | `templates/_extensions/quorum/` | Built |
| Jobs table and worker (`SKIP LOCKED`, 3 attempts, 30 s / 2 min backoff, 15 min stale) | `api/app/jobs/` | Built |
| Web export buttons polling `/jobs/{id}` | `web/app/documents/versions/[versionId]/export-buttons.tsx` | Built |
| Word watermark on every page, ADR-0004, proposal sample | PR #16 | Open, not merged |
| Render isolation (D2-4), evidence appendix, exact section preview | contract section 8 "Proposed" | **Not built** |

### 1.2 Functional requirements

| ID | Requirement | Source | Status |
|---|---|---|---|
| FR-R1 | Any readable version renders to DOCX and PDF with its document's company template | Module plan D2-2, D2-3 | Built |
| FR-R2 | Every non-approved export carries a watermark on every page; every export carries version, state and commit SHA | Spec section 9, rule 2 | Built (Word every page: PR #16) |
| FR-R3 | Gaps show "MISSING: …", missing inputs show "INPUT NEEDED: key" | Rules 3, 4 | Built |
| FR-R4 | Rendering is a background Job; the same output is never rendered twice | Rule 7, spec section 9 | Built (defects F2, F4, F5) |
| FR-R5 | An evidence appendix lists each claim, its state and its sources | Spec section 9, module plan D2-2 | **To build** (needs `claims/*.json`, format proposed in contract 4.5) |
| FR-R6 | After a save the author can see the exact rendered look of one section | Module plan D2-2, M8 | **To build** (spike first) |
| FR-R7 | Old exports that nobody needs are removed; approved exports are kept | New (F6) | **To build** |
| FR-R8 | Charts placed by M7 as PNGs appear in both formats | D3-3 | Nothing to build in M3 beyond a test; M7 owns chart creation |

### 1.3 Non-functional requirements

| ID | Requirement | Target | Basis |
|---|---|---|---|
| NFR-R1 Security | Rendering cannot run document code, read files outside the render folder, or reach the network | Proven by tests (code cell, path escape, network) | Rule 6, spec section 9, D2-4 |
| NFR-R2 Isolation | A render runs with capped memory, CPU, process count and time | 1 GB, 1 CPU, 256 pids, 180 s (Recommendation) | Measured peak 158 MB, 5.2 s worst case |
| NFR-R3 Latency | Seed tender export ready (job succeeded) within 10 s of the click on the demo laptop, cold cache; cached export under 1 s | Recommendation | Measured 1.1–1.7 s render + up to 2 s worker poll |
| NFR-R4 Determinism | Same commit + template + state + renderer version gives the same document content | Cache correctness | |
| NFR-R5 Privacy | Logs, Job rows and error codes carry ids, states, times and short codes only | Rule 8 | Built pattern, keep it |
| NFR-R6 Tenancy | Every row and file path is scoped by `org_id` from the session; other orgs get 404 | Rule 1 | Built pattern, keep it |
| NFR-R7 Portability | Works on Windows (Docker Desktop or not) and Linux CI | Constraints | |
| NFR-R8 Readability | Code a second-year student can follow; no new framework | AGENTS.md | |

### 1.4 Use cases

1. **Author exports a draft** to check the look before submitting (watermarked).
2. **Reviewer exports a submitted version** to read it offline (watermarked).
3. **Author downloads the approved version** to send to the client (no watermark, SHA on last line).
4. **Anyone re-downloads** an export (cache hit, instant).
5. **Author checks one section's exact look** right after saving (preview).
6. **Reviewer checks the evidence** behind claims in the exported PDF (appendix).

### 1.5 Assumptions

| # | Assumption | If wrong |
|---|---|---|
| A1 | The demo runs on a team laptop with Docker Desktop available, not on a hosted server | The Docker runner needs a sidecar design instead (ADR-0007, "future") |
| A2 | Volume is tiny: tens of exports a day, one worker | Concurrency work stays minimal; revisit before any real deployment |
| A3 | `claims/<key>.json` keeps a snapshot of each evidence quote (contract 4.5 shows `quote`, `source_title`, `location`) | If evidence is only referenced by id, the appendix would need Memory at render time and the cache would no longer be safe |
| A4 | Quarto stays pinned at 1.11.9 for the FYP | Any upgrade bumps the renderer version and re-runs the render tests |
| A5 | The exact section preview is a nice-to-have; markdown-it preview already covers editing | If the supervisor expects it, raise its priority |

### 1.6 Open questions (only those that change decisions)

1. **Does a missing input block approval?** (Open in the module plan handoff.) Not M3's decision, but if yes, the appendix should list missing inputs too. Default here: the appendix lists claims only; missing inputs stay inline.
2. **Exact preview: keep or cut?** Spike R3-S1 measures cost; the team decides from the numbers.

---

## 2. Market and ecosystem research

The question for each: does it replace, extend or help Quorum's Quarto pipeline? Quorum needs **one Markdown source → branded DOCX and PDF**, offline, free, with cross-references, and with document text treated as data.

### 2.1 Open-source engines and libraries

**Quarto (Pandoc + Typst)** — https://quarto.org · licence MIT
- What: publishing system around Pandoc; renders `.qmd` to DOCX (reference doc), Typst PDF, HTML and more. Lua shortcodes/filters, includes, cross-references, `_brand.yml`.
- Fact: 1.11.9 bundles Pandoc 3.10 and Typst 0.15.1 (measured). Quarto 1.11 was released early for a Deno security update (https://quarto.org/docs/prerelease/1.11/index.html).
- Performance (measured): 1.1 s DOCX, 1.7 s PDF for the seed; about 5 s for 120 sections; ~158 MB.
- Strengths: one source, both formats; already integrated and tested. Weaknesses: ~300 MB install; Deno + Pandoc + Typst process tree; startup cost per render (most of the 1 s).
- **Decision: adopt (already adopted, ADR-0004).**

**Pandoc** — https://pandoc.org · GPL-2.0-or-later
- Fact: Pandoc's own security note says `--sandbox` limits IO in readers and writers only, not filters or PDF production, and that HTML it generates from untrusted input should be sanitised (https://pandoc.org/chunkedhtml-demo/19-a-note-on-security.html).
- Fact: CVE-2023-35936 (arbitrary file write via crafted image data URI with PDF output or `--extract-media`), fixed in 3.1.4 (https://nvd.nist.gov/vuln/detail/CVE-2023-35936). Quarto 1.11.9 ships 3.10. A **system** Pandoc on PATH can be older (we found 3.1.3 in the sandbox): another reason for R3-01.
- Decision: **integrate through Quarto only**; always use the bundled binary.

**Typst** — https://typst.app · Apache-2.0
- Fact: Typst only reads files inside the project root, and downloads `@preview` packages on demand into a cache (https://github.com/typst/packages). Measured: offline, a `@preview` import fails.
- Fact: Typst 0.11.1 fixed a path traversal that let images outside the project be embedded (https://redirect.github.com/typst/typst/releases). 0.15.1 is well past it.
- Decision: **integrate through Quarto**; templates must not import `@preview` packages (vendor them in the template folder instead).

**Gotenberg** — https://gotenberg.dev · MIT
- What: Docker HTTP API that converts HTML/Markdown via Chromium and Office files via LibreOffice to PDF, plus merge/stamp/sign stages.
- Fit: would replace Typst for PDF only by going DOCX → PDF through LibreOffice. That gives "PDF looks like Word" but loses the Typst page design, adds a ~1 GB+ service, and LibreOffice fidelity on custom Word styles is its own project.
- Decision: **avoid** for now. Keep as the fallback if Typst PDF ever proves unworkable (risk RR-10).

**Carbone** — https://carbone.io · Community Edition under the Carbone Community Licence (not OSI open source; bars offering it as a hosted document-generation service) per its LICENSE
- What: fills DOCX/ODT/XLSX templates with JSON (`{d.field}` markers); PDF through LibreOffice.
- Fit: template-merge model (fill fields), not a document model (sections, cross-refs, claims). Quorum documents are authored prose.
- Decision: **avoid** (wrong model, licence friction, LibreOffice dependency).

**docxtpl (python-docx-template)** — https://pypi.org/project/docxtpl/ · LGPL-2.1
- What: Jinja2 tags inside a Word template. Fact: Quorum used docxtpl in an earlier iteration of the project.
- Fit: Word only; no PDF; no shared source with the editor; every feature (tables, cross-refs, footnotes) by hand.
- Decision: **avoid** (superseded by ADR-0004).

**WeasyPrint** — https://weasyprint.org · BSD
- What: HTML + CSS paged media → PDF, in Python. Its docs warn that untrusted HTML/CSS brings security problems.
- Fit: PDF only, still needs a Word path; would make the HTML preview and PDF share CSS, which is attractive but a second rendering pipeline.
- Decision: **avoid** for export. Not needed for preview either (see ADR-0009).

**vl-convert-python** — https://pypi.org/project/vl-convert-python/ · BSD-3
- Fact: converts Vega-Lite to SVG/PNG with no browser or Node.js; self-contained wheel.
- Fit: M7 makes chart PNGs at write time, so M3 just includes pictures. Rendering never runs chart code.
- Decision: **integrate in M7, not M3** (already in the module plan's library list).

**LibreOffice headless / unoconv** — https://www.libreoffice.org · MPL-2.0
- Fit: DOCX → PDF. Same verdict as Gotenberg. **Avoid.**

### 2.2 Commercial products

| Product | What it does | Model | Fit for Quorum | Decision |
|---|---|---|---|---|
| DocRaptor / Prince (https://docraptor.com) | HTML+CSS → PDF via the Prince engine; DocRaptor plans from $15/month, Prince server licence a one-time purchase (DocRaptor's own page) | SaaS / licence | PDF only; sends document text to a third party (breaks the free-only and processor rules) | Avoid |
| PDFMonkey, APITemplate.io, PDF Generator API | JSON + HTML/visual template → PDF; per-document pricing with small free tiers | SaaS | Template-merge model; PDF only; third-party processor | Avoid |
| Docmosis | Word/ODT template + data → PDF/DOCX; self-hosted or SaaS | Commercial | Template-merge; licence cost | Avoid |
| Carbone Enterprise | As Carbone, hosted or on-prem | Commercial | As above | Avoid |

**Pattern across the market:** commercial "document generation" is almost all **template-merge** (a fixed layout with fields). Quorum's documents are authored, versioned prose with claims, closer to technical publishing. That is why a publishing engine (Quarto) fits better than any merge API, and why no product here is worth integrating.

**Ideas worth borrowing (no dependency):**
- Gotenberg's "stages" idea → our output validation step after render (R3-05).
- PDFMonkey/APITemplate "template versioning with rollback" → already have immutable `name@vN` folders.
- Gotenberg's stateless container → the Docker runner shape (ADR-0007).

### 2.3 Isolation options

| Option | Fact | Decision |
|---|---|---|
| `docker run --network none --read-only --cap-drop ALL --pids-limit --memory --cpus --user` | All are standard `docker run` flags (https://docs.docker.com/reference/cli/docker/container/run/). OWASP: never mount the Docker socket into a container; drop all capabilities (https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) | **Adopt** as runner `docker` (ADR-0007) |
| Long-lived renderer sidecar on an internal-only Docker network | No per-render container start; worker never needs the Docker socket | Future, if hosted |
| gVisor / Firecracker | Stronger isolation | Avoid: Windows dev, overkill for synthetic demo data |
| Linux namespaces directly (`unshare`, bubblewrap) | Works (used for our offline test) | Avoid: Linux only; team develops on Windows |
| Official Quarto images (`ghcr.io/quarto-dev/quarto`) | Published by quarto-dev | Integrate as the base image, pinned by version and digest (R3-S2 checks a 1.11.9 tag exists; else install the release tarball in our own Dockerfile) |

## Sources
- Quarto 1.11 notes: https://quarto.org/docs/prerelease/1.11/index.html
- Pandoc security: https://pandoc.org/chunkedhtml-demo/19-a-note-on-security.html · CVE-2023-35936: https://nvd.nist.gov/vuln/detail/CVE-2023-35936
- Typst packages: https://github.com/typst/packages · Typst releases: https://redirect.github.com/typst/typst/releases
- Gotenberg: https://gotenberg.dev · https://github.com/gotenberg/gotenberg
- Carbone: https://github.com/carboneio/carbone · https://hub.docker.com/r/carbone/carbone-ee
- docxtpl: https://pypi.org/project/docxtpl/
- WeasyPrint: https://pypi.org/project/weasyprint/
- vl-convert: https://github.com/vega/vl-convert
- DocRaptor/Prince: https://docraptor.com/prince
- PDF API comparisons: https://pdfgeneratorapi.com/comparison/pdfmonkey-vs-pdf-generator-api
- Docker run reference: https://docs.docker.com/reference/cli/docker/container/run/ · OWASP Docker cheat sheet: https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html
- Quarto container packages: https://www.github.com/orgs/quarto-dev/packages/container/package/quarto
