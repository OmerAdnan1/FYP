# Testing strategy: M3

Rules from AGENTS.md hold: fakes for Memory/checker/models (`USE_FAKES=true`), never the network, a cross-org test on every new route, fix code not tests. Render tests need Quarto: they **skip on laptops without it but must never skip in CI** (CI already installs 1.11.9). Docker tests are marked `@pytest.mark.docker` and run in a separate CI job that has Docker.

## Levels

| Level | What | Where | Examples (new in this plan in **bold**) |
|---|---|---|---|
| Unit | Pure functions, no Quarto | `api/tests/export/` | `Stamp.watermark`; **`validate()` on good/truncated PDF, zip without `word/document.xml`, oversize**; **`renderer_version` changes when an extension file changes**; **`find_pandoc` order**; **retention rule selection** |
| Runner | Process control with stand-in scripts | `test_runner.py` | **Fake quarto spawning a child is killed with the child within timeout + 2 s**; **non-zero exit → `render_failed`**; **missing binary → `quarto_missing`** |
| Integration (Quarto) | Real renders, temp folders | `test_quarto.py`, `test_templates.py` | Built: code never runs, unsafe paths refused, stamps. **Evidence appendix in both formats; injection-looking quote stays literal; broken claims file → visible sentence** |
| Integration (API + Jobs + DB) | TestClient, real PostgreSQL, worker `run_one` | `test_export_api.py` | Built: cache, retry, cross-org. **Row without file heals; duplicate insert race; new codes recorded; transaction closed during render (assert no open tx via `db.in_transaction()` inside a fake runner)** |
| Contract | The JSON shapes in contract.md | `test_export_contract.py` | **`JobOut` keys and types for queued/succeeded/failed; `result` has exactly `render_output_id` and `cached`; download headers; every error code in `service.py` appears in `web/lib/jobs.ts`** (a test that reads both files) |
| Template | Every template folder | `test_templates.py` | Built: committed styles match `template.json`. **No `@preview` import; no `.typ` path outside the folder** |
| Security | Abuse cases | `test_render_security.py` | **Network blocked in Docker runner; read-only root (write to `/` fails); runs as non-root; document cannot set `quorum-render` or `evidence`; `{{< include /etc/passwd >}}` refused by format check and path check**; built: code cell, raw block |
| E2E | Browser flow | `web/e2e/review-flow.e2e.ts` | **Export approved PDF from the UI: link appears, file starts with `%PDF`, no `DRAFT` text** |
| Performance | Timing, not pass/fail in CI | `app/export/bench.py` | **Seed and 20x seed, DOCX/PDF, local and docker, median of 3** |
| Load | Small burst | manual script | **20 render requests across 5 documents with 1 and 2 workers: all succeed, no duplicate rows, no orphan files** |
| Failure/recovery | Kill and lose things | `test_export_api.py`, manual | **Worker killed mid-render → Job re-claimed after stale window (time-travel in test by setting `locked_at`); file deleted → heals; Docker daemon stopped → `runner_unavailable` then success after restart** |

## Measurable acceptance

| Criterion | Target | How measured |
|---|---|---|
| Suite green with a stray system Pandoc on PATH | 315+ tests pass | CI step that installs distro `pandoc` first, then runs pytest |
| Export latency, seed, cold, demo laptop, `local` | ≤ 10 s click → downloadable | Playwright timing + `duration_ms` |
| Export latency, seed, cold, demo laptop, `docker` | ≤ 15 s | same; if missed see ADR-0007 fallback |
| Cached export | ≤ 1 s POST → succeeded Job | API test timing |
| Timeout clean-up | 0 leftover processes/containers 5 s after a timeout | runner test (`pgrep`/`docker ps`) |
| Network in Docker runner | connection attempt fails | docker-marked test |
| Peak memory per render | < 1 GB limit (measured ~158 MB today) | `docker stats` sample in bench |
| Retention | 0 approved outputs removed; all eligible drafts removed | sweep test |
| Logs | 0 lines containing section text in a render with a known marker string | caplog test |

## Fixtures

- Seed documents (`alpha-tender`, `alpha-proposal` from PR #16), plus **hand-written `claims/*.json`** for the appendix (synthetic, Alpha/Beta only).
- A 20x seed generator (as in `bench.py`) for performance; not committed as files.
- Stand-in `fake_quarto` scripts for runner tests (POSIX shell and a `.cmd` for Windows).
