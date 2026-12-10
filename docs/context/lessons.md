# Lessons

Corrections and gotchas learned while working, so the next session (any agent, any person) doesn't repeat them. One line each: the rule, then why. Newest first.

When the same lesson shows up twice, move it into `AGENTS.md` in a PR and delete it here.

<!-- Format:
- YYYY-MM-DD · <rule to follow>. Why: <what went wrong or what is non-obvious>.
-->

- 2026-12-11 · Give made-up keys in tests an obviously fake, low-randomness value such as `"test-key-not-real"`. Why: gitleaks in pre-commit flagged `"ff-key-must-never-be-logged-7f3a"` as a real secret and blocked the commit; don't silence it with `gitleaks:allow`.
- 2026-12-11 · Regenerate `web/lib/api-types.ts` without a running API: dump `app.openapi()` to a JSON file (with `DEV_LOGIN=true` set for that command), run `npx openapi-typescript <file> -o lib/api-types.ts`, then `npx prettier --write lib/api-types.ts`. Why: the API needs `.env` and a database to start, and the committed file is prettier-formatted, so skipping prettier gives a 3,000-line diff.
- 2026-12-10 · After writing a test first, run `uv run ruff check --fix <test file>` once the module it imports exists. Why: the format hook sorts the test's imports while the module is still missing, files it with the third-party imports, and `ruff check` then fails on the import order.
- 2026-12-09 · Use Quarto's bundled Pandoc, never a system one (`find_pandoc` order: configured, Quarto's, PATH). Why: a system Pandoc 3.1.3 on PATH made the format check reject valid documents that Quarto renders (ADR-0006).
- 2026-12-07 · Add an import in the same edit as its first use (or after it). Why: the format hook runs `ruff --fix` after every edit and deletes an import that isn't used yet.
- 2026-12-07 · Don't use Quarto's brand `logo` for Typst; put logos in the template's `page.typ` header. Why: the brand logo sets the page background, which replaces the DRAFT watermark.
- 2026-12-07 · Write picture paths as `assets/<name>`, never `../assets/`. Why: Quarto's include pastes sections into `document.qmd`, and Typst refuses paths outside the project.
- 2026-12-07 · For Python or Lua strings with `\n` or backslashes, use the Edit tool or a script file, not a shell heredoc. Why: heredoc edits repeatedly mangled escapes and broke the code.
