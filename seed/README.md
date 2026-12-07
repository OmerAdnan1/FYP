# seed

Synthetic demo data for the two fictional organizations, **Alpha** and **Beta**. This is the only data allowed in the repo, in tests and on staging (report A10, [Data and privacy policy](../docs/DATA-AND-PRIVACY-POLICY.md)).

- Never add real client or company documents, tenders, transcripts, names or emails.
- Keep Alpha and Beta clearly separate. Cross-organization tests use both.
- Files that are too large for git (over 1 MB) don't belong here; generate them with a script instead.

## documents/
Sample documents in exactly the layout the version store writes (module contract §4): `document.qmd`, `sections/s-<8 hex>.qmd`, `data/inputs.json`, `assets/img-<16 hex of SHA-256>.png` and `_quarto.yml`. Each has a gap, a supplied input and a missing one; `alpha-tender` uses `alpha-tender@v1`, `alpha-proposal` the starter. `api/tests/export/test_samples.py` checks the layout and the format check and renders both. Render one by hand (from `api/`): `uv run python -m app.export.quarto ../seed/documents/alpha-tender --to pdf --template alpha-tender@v1 -o tender.pdf`.
