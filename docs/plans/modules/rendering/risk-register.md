# Risk register: M3

Likelihood / impact: L, M, H. Owner: Person A unless noted.

| ID | Type | Risk | L | I | Mitigation | Trigger to act |
|---|---|---|---|---|---|---|
| RR-01 | Technical | Format check and renderer use different Pandoc versions (**seen**: 4 failures with system Pandoc 3.1.3) | H | H | R3-01: bundled Pandoc first; CI version-equality check | Any machine with `pandoc` installed separately |
| RR-02 | Technical | Lost render file makes an export 404 forever (**seen**) | M | H | R3-02 self-heal | — |
| RR-03 | Technical | Timed-out render leaves Pandoc/Typst running (**seen** with stand-in) | M | M | R3-03 process-tree kill; Docker `kill` | Worker CPU stays high after a timeout |
| RR-04 | Technical | Cached outputs keep an old look after extension changes | H | M | R3-04 `renderer_version` in key | Any edit under `_extensions/quorum/` |
| RR-05 | Technical | Docker Desktop on Windows makes each export slow (container start, bind mounts) | M | M | R3-S2 measures; fallback: docker only for submitted/approved | Spike numbers over 15 s |
| RR-06 | Technical | Windows process-tree kill behaves differently | M | M | `taskkill /T /F`; test on a team laptop | — |
| RR-07 | External dependency | Quarto upgrade changes output or breaks Lua APIs | M | H | Pin 1.11.9 in README, CI and Dockerfile; renderer version; full render suite on upgrade | Any version bump PR |
| RR-08 | External dependency | No official Quarto image tag for 1.11.9 | M | L | Build from the release tarball in our Dockerfile | Spike R3-S2 |
| RR-09 | Security | A template imports a Typst `@preview` package → network fetch (blocked in Docker, works locally → "works on my machine") | M | M | R3-07 template rule; Docker runner proves offline | — |
| RR-10 | Technical | Typst PDF can't meet a template need (complex Word-like layout) | L | M | Keep Gotenberg/LibreOffice as a documented fallback, not built | A template request Typst can't express |
| RR-11 | Licensing | Bundled fonts or logos with unclear licences | L | M | Only OFL/open fonts in `fonts/` with licence file; synthetic logos | New template PR |
| RR-12 | Licensing | Copyleft concerns (Pandoc GPL) | L | L | Pandoc runs as a separate process, not linked; no distribution of a combined binary beyond the official Quarto install | Packaging for a customer |
| RR-13 | Maintenance | Evidence appendix couples M3 to M5's claims shape | M | M | Shape lives in `contracts/` (team-approved); filter ignores unknown fields | Contract 4.5 change |
| RR-14 | Maintenance | Exact preview adds a second rendering path to maintain | M | M | Spike first; cut if cost > value (A5) | Spike result |
| RR-15 | Technical | Disk fills with draft exports | M | L | R3-08 retention | `RENDER_DIR` > 1 GB |
| RR-16 | Security | Preview HTML runs script in the app origin | L | H | CSP + sandboxed iframe, served from an API route not the web origin | Only if R3-12 is built |
| RR-17 | Technical | Long render holds a pooled DB connection in a transaction (Supabase 5-connection cap) | M | M | R3-14 | Pool exhaustion errors |
| RR-18 | Schedule | M3 work competes with D3-2 (AI writer), the bigger demo item | H | H | Critical path is ~8 days; appendix and preview can slip without breaking the demo | Slip of more than a week |
| RR-19 | Process | Contract/migration changes need whole-team approval | M | M | Open the migration PR early (R3-04) | Review waiting > 2 days |
