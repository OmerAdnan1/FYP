# ADR-0007: Render isolation through a runner (local or Docker)

- **Status:** Proposed
- **Date:** 2026-12-09
- **Deciders:** team
- **Report impact:** Ch5 security of document rendering (spec section 9 "no network"); module plan D2-4

## Context
The spec says rendering runs with no network access (D2-4). Today Quarto runs as a plain subprocess of the worker with a 180 s timeout. Facts found on 2026-12-09: (1) the seed documents render to DOCX and PDF with networking removed entirely (`unshare -n`), so isolation does not break rendering; (2) a Typst `@preview` import fails offline, so templates must vendor packages; (3) a timeout from `subprocess.run` kills only the direct child, so grandchildren (Pandoc, Typst) can keep running. The team develops on Windows; CI is Linux; the demo runs on a laptop (assumption A1).

## Decision
Add a small `Runner` interface with two implementations. `LocalRunner` (default in dev and CI) runs Quarto in its own process group and kills the whole tree on timeout. `DockerRunner` (used for the demo, `RENDER_RUNNER=docker`) runs each render in a fresh container: `--network none --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit 256 --memory 1024m --cpus 1 --user 1000:1000`, a tmpfs `/tmp`, only the temp render folder mounted, image pinned to Quarto 1.11.9. The worker runs on the host; the Docker socket is never mounted into any container.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| Runner with local + per-render Docker (chosen) | Meets D2-4 for the demo; dev and CI stay fast and Docker-free; same code path | Container start per render (to measure, R3-S2); needs Docker Desktop running for the demo |
| Always Docker | One behaviour everywhere | Every developer and every test needs Docker; slower tests |
| Long-lived renderer sidecar on an internal-only network | No per-render start; no Docker socket even when hosted | A new HTTP service to build and secure; more than the demo needs |
| Whole worker in a container with no network | Simple idea | The worker needs PostgreSQL, so it can't have "no network" |
| gVisor/Firecracker/bubblewrap | Stronger or lighter isolation | Linux only or heavy; not for Windows laptops |

## Consequences
- New settings `RENDER_RUNNER`, `RENDER_IMAGE`, limits; a `docker/renderer/Dockerfile`.
- Docker-marked tests (network blocked, read-only root, non-root user) run in their own CI job.
- Templates may not import Typst `@preview` packages (R3-07), which also makes local and Docker renders identical.
- If R3-S2 shows Docker Desktop is too slow for interactive exports, use Docker for submitted/approved versions only and record that change here.
- Hosting later: replace `DockerRunner` with a sidecar runner; nothing else changes.

## Change (2026-12-09, before acceptance)
The user decided against Docker for the demo. Build the `Runner` interface with `LocalRunner` only; `DockerRunner` (and R3-S2, R3-06) wait until hosting needs it. Without Docker, the guards are: Quorum's own `_quarto.yml` with execution off, the format check and a `document.qmd` shape check before every render, a cleaned environment for Quarto (no server secrets, proxies pointed at a closed local port), process-tree kill on timeout, and no `@preview` imports in templates (R3-07). Leftover risk: a feature that reaches the network without honouring proxy variables. A Windows Firewall outbound rule for the Quarto tools on the demo laptop would close it (needs admin rights).
