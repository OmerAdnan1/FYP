# Synthetic RFPs (M6)

Fictional Beta Ltd tenders for the M6 demo, tests and eval (plan `docs/plans/modules/rfp-requirements.md`, ticket #33). Synthetic data only: never put a real tender here (real ones go in the git-ignored `uploads/`).

| Folder | Use | Planted cases |
|---|---|---|
| `beta-rfp-2026-21/` | Demo, tests, prompt tuning | Mixed numbering, lead-in list, compliance-matrix table, compound sentence, should/may, no-keyword items, prohibition, condition, contradiction (4.2.3 vs B.1), duplicate on two pages, vague item, "Structure of the proposal", one hidden white 1 pt injection line (4.3) |
| `beta-rfp-2026-34/` | **Held out**: final eval numbers only, never used while tuning prompts | Lead-in list, table, prohibition, condition, no-keyword item |

Each folder has `rfp.qmd` (the source), the rendered PDF and DOCX, `answer-key.csv` (one row per requirement; a compound sentence has one row per part) and `structure-key.json` (the response structure, rules, tender details and how many injection lines are planted). `beta-rfp-2026-21` also has `-clean` copies without the injection line, for the eval's injection diff.

Re-render after changing `rfp.qmd` (Quarto must be on PATH):

```sh
cd seed/rfp/beta-rfp-2026-21
quarto render rfp.qmd --to typst --output beta-rfp-2026-21.pdf
quarto render rfp.qmd --to docx --output beta-rfp-2026-21.docx
quarto render rfp.qmd --to typst -M clean:true --output beta-rfp-2026-21-clean.pdf
quarto render rfp.qmd --to docx -M clean:true --output beta-rfp-2026-21-clean.docx
rm -rf rfp.typ .quarto
```
