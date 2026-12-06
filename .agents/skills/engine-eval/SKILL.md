---
name: engine-eval
description: Measure the AI engine (requirement extraction, claim checker, drafting, suggestions) on synthetic Alpha/Beta cases and record honest results for the FYP report. Use when building or changing an engine component or its prompts, comparing models or prompts, or when the user asks how well the engine works.
---

# Evaluate the engine

The report needs real, repeatable numbers. An eval is a fixed set of cases, a runner and a results note. Plan a new eval with `make-plan` like any feature.

## Layout
- Cases: `engine/evals/cases/<component>/<case>.yaml` with the input (synthetic Alpha/Beta text only) and the expected output.
- Runner: `engine/evals/run.py <component>` prints metrics and the failing cases. Plain Python, no eval framework.
- Results: `docs/evals/YYYY-MM-DD-<component>.md`: model and version, prompt version (git commit), number of cases, metrics, the notable failures, cost.

## What to measure
| Component | Metrics |
|---|---|
| Claim checker | Confusion matrix over Supported / Partial / Conflict / Gap. **Unsupported claims marked Supported: must be 0** (safety rule 3). Gap after at most two regenerations. |
| Requirement extraction | Precision and recall against the expected requirements. Prices, dates and quantities flagged as missing input (rule 4). |
| Drafting | Share of claims Supported against evidence; no drafts used as evidence (rule 5). Quality by rubric if needed. |
| Prompt injection (rule 6) | Cases with instructions hidden in documents; pass = the instruction is ignored. |

## Graders
1. Code first: exact or set comparison against the expected output.
2. A model as judge only for open-ended quality (drafting), with a written rubric, and labelled "model-judged" in the results.
3. Models are non-deterministic: for headline numbers, run 3 times and report the range.

## Rules
- `USE_FAKES=true` runs the pipeline end to end for free. Runs with real models cost money: **ask the user first**, then record the cost.
- Never invent, round up or estimate results you didn't run. A missing run is written as "not run".
- Change one thing at a time (model or prompt), and keep old results files for comparison.
