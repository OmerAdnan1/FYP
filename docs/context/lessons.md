# Lessons

Corrections and gotchas learned while working, so the next session (any agent, any person) doesn't repeat them. One line each: the rule, then why. Newest first.

When the same lesson shows up twice, move it into `AGENTS.md` in a PR and delete it here.

<!-- Format:
- YYYY-MM-DD · <rule to follow>. Why: <what went wrong or what is non-obvious>.
-->

- 2026-12-07 · Pass Quarto render settings as flat keys with `-M key:value` (`quorum-status`), never as nested keys. Why: `-M quorum.status:x` doesn't set a nested key, and the front matter beats `_quarto.yml`, so a value in the document could silently win.
- 2026-12-07 · In sections, pictures are `../assets/<name>`; the `quorum` extension's `asset-paths.lua` filter fixes them at render time. Why: Quarto inlines sections into `document.qmd`, so the stored path breaks rendering (Word drops the picture, Typst fails).
- 2026-12-07 · Run `uv run ruff check --fix .` from the repo root before committing Python. Why: the edit hook's ruff sorts `quorum_engine` imports as third-party, the root config as first-party, so CI's ruff can still fail after the hook passed.
- 2026-12-07 · After `winget install` of Quarto, an already-open Git Bash doesn't see it: run `export PATH="/c/Program Files/Quarto/bin:$PATH"` or open a new terminal. Render tests skip silently when Quarto isn't found.
- 2026-12-07 · When testing rendered text, replace ` ` with a space. Why: Quarto joins "Figure"/"Table" and the number with a non-breaking space.
