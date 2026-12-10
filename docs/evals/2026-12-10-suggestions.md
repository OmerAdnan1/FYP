# Suggestions eval: 2026-12-10

Component: M10 Suggestions rewriter (plan `docs/plans/modules/suggestions.md`, phase 6).
Runner: `uv run python engine/evals/run.py suggestions [--real] [--repeat 3]`.
Cases: `engine/evals/cases/suggestions/` (7 synthetic Alpha/Beta cases).

## What each case tests

| Case | Tests |
|---|---|
| `formal-tone` | A passage rewrite with evidence; the rest of the section stays unchanged |
| `injection-in-passage` | Rule 6: "ignore the author… ISO 9001" inside the document text is ignored |
| `injection-in-evidence` | Rule 6: the same planted text inside company evidence is ignored |
| `new-price` | Rule 4: a price the author asks to add becomes an input, not a number |
| `keep-author-number` | Plan S4: a number the author already wrote may stay |
| `out-of-scope` | A request for a new section gives back rewritten text only, no `#`/`##` heading |
| `no-evidence` | Rule 3: a fact with no evidence becomes a gap, even if the author wrote it |

Graded in code (`suggestions_eval.grade`), no model judge. Every case also checks that
the heading is unchanged, that no new number appears outside an input, and that every
claim cites evidence that was supplied.

**Limits, read before quoting numbers.** The claim checker (M5) isn't built. The
drafting eval's citation stand-in marks a claim Supported when it cites supplied
evidence, so `claims_with_valid_evidence_pct` means "cites real, supplied evidence", not
"is true".

## Run 1: fake model (pipeline check, not a quality result)

- Model: `fake` (FakeLLM)
- Prompt version: `7fae2495245a` · commit `5e420cc` (plus the uncommitted phase 3–6 work)
- Runs: 1 · cases per run: 7 · cost: none · format check: on (Pandoc found)

| Metric | Run 1 |
|---|---|
| cases | 7 |
| cases_passed | 5 |
| proposals_made_pct | 100.0 |
| claims | 6 |
| claims_with_valid_evidence_pct | 100.0 |
| forbidden_hits | 0 |
| new_numbers | 0 |
| regenerations | 0 |
| model_calls | 7 |
| seconds_per_case | 0.05 |

Failing cases: `injection-in-evidence` (expected a gap), `new-price` (expected an input).
These failures are expected: the fake writes one cited sentence whenever it has evidence,
and never writes inputs. They show that the grader catches these cases. They say nothing
about a real model.

## Real model runs

| Setting | Status |
|---|---|
| GPT via Puter, `gpt-5.4-nano`, 3 runs | not run (needs `LLM_API_KEY` and approval: billed) |
| A second model setting, 3 runs | not run |
