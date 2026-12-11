"""M6 requirement-extraction eval (plan phase 7, AT-07, ticket #44): run the pipeline on a
synthetic RFP folder and score it against its answer key. Matching rules: rfp_score.py.

    uv run python engine/evals/rfp_eval.py --rfp seed/rfp/beta-rfp-2026-21 --model fake
    uv run python engine/evals/rfp_eval.py --rfp seed/rfp/beta-rfp-2026-21 --model real \\
        --budget-usd 0.50 --repeats 3

`--model fake` uses FakeLLM: free, checks the harness, says nothing about quality.
`--model real` calls the model in the API settings (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL),
the same way api/app/llm.py builds it. It is billed: ask first (engine-eval skill). It
needs `--budget-usd` (at most 1.50, the M6 total), prints a cost estimate and refuses to
start when the estimate is over the budget, and stops when the counted tokens reach it.
`beta-rfp-2026-34` is held out: run it only for the final numbers, never while tuning.

Each run prints a Markdown report and writes the full result as JSON to docs/evals/
(`YYYY-MM-DD-rfp-<rfp>-<model>.json`). Copy the table into a dated results note; never
edit the numbers.
"""

import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO / "docs" / "evals"
sys.path.insert(0, str(Path(__file__).parent))

import rfp_score  # noqa: E402

from quorum_engine.drafting.fake import FakeLLM  # noqa: E402
from quorum_engine.llm import ModelTimeout, ModelUnavailable  # noqa: E402
from quorum_engine.requirements.pipeline import (  # noqa: E402
    PROMPT_VERSION,
    Extraction,
    extract_requirements,
)

MAX_BUDGET_USD = 1.50  # the whole M6 budget for real calls (plan, Handoff)

# Cost estimate assumptions, deliberately cautious: about 3 characters per token (English
# prose is nearer 4), a real answer twice as long as the fake's, and 300 extra completion
# tokens per call for reasoning.
CHARS_PER_TOKEN = 3
ANSWER_FACTOR = 2
REASONING_TOKENS_PER_CALL = 300


@dataclass(frozen=True)
class Price:
    input_per_million: float  # USD per 1M prompt tokens
    output_per_million: float  # USD per 1M completion tokens

    def cost(self, prompt_tokens: float, completion_tokens: float) -> float:
        return (
            prompt_tokens * self.input_per_million + completion_tokens * self.output_per_million
        ) / 1_000_000


# OpenAI list prices (standard tier, no cached input), checked 2026-12-11 at
# https://developers.openai.com/api/docs/models/gpt-5.4-nano (gpt-5.4-mini from the
# comparison table on the same page). Puter's own charges were not checked. Any other
# model needs --price-in and --price-out.
PRICES = {
    "gpt-5.4-nano": Price(0.20, 1.25),
    "gpt-5.4-mini": Price(0.75, 4.50),
}


class BudgetReached(Exception):
    """The counted tokens of this eval cost as much as its budget: no more model calls."""


class BudgetedLLM:
    """Wraps a model that counts its tokens (`OpenAICompatibleLLM.tokens`) and refuses a
    call once the money spent reaches the budget. The check is before each call, so a run
    can go over by at most the calls already in flight (one, while extraction is serial)."""

    def __init__(self, inner: Any, price: Price, *, budget_usd: float):
        self.inner = inner
        self.price = price
        self.budget_usd = budget_usd

    @property
    def tokens(self) -> dict[str, int]:
        return self.inner.tokens

    def spent_usd(self) -> float:
        return round(self.price.cost(self.tokens["prompt"], self.tokens["completion"]), 6)

    def complete_json(self, system: str, user: str, schema: Any) -> Any:
        if self.spent_usd() >= self.budget_usd:
            raise BudgetReached(f"spent ${self.spent_usd():.4f} of ${self.budget_usd:.2f}")
        return self.inner.complete_json(system, user, schema)


def price_for(model: str, price_in: float | None, price_out: float | None) -> Price | None:
    """Both flags win over the table; None when the price of `model` is unknown."""
    if price_in is not None and price_out is not None:
        return Price(price_in, price_out)
    return PRICES.get(model)


def budget_problem(budget_usd: float | None, *, estimate_usd: float) -> str | None:
    if budget_usd is None:
        return "--budget-usd is required for a real run"
    if not 0 < budget_usd <= MAX_BUDGET_USD:
        return f"--budget-usd must be above 0 and at most {MAX_BUDGET_USD:.2f}"
    if estimate_usd > budget_usd:
        return f"the estimate ${estimate_usd:.4f} is over the budget ${budget_usd:.2f}"
    return None


class PromptMeter:
    """FakeLLM that also measures what a real model would be sent and would answer."""

    def __init__(self) -> None:
        self.fake = FakeLLM()
        self.calls = 0
        self.prompt_chars = 0
        self.answer_chars = 0

    def complete_json(self, system: str, user: str, schema: Any) -> Any:
        answer = self.fake.complete_json(system, user, schema)
        self.calls += 1
        # OpenAICompatibleLLM adds the JSON schema to the system text.
        schema_text = json.dumps(schema.model_json_schema())
        self.prompt_chars += len(system) + len(user) + len(schema_text)
        self.answer_chars += len(answer.model_dump_json())
        return answer


def estimate_usd(pdf: bytes, price: Price, *, runs: int) -> float:
    """A dry run with the fake model counts the real prompts; see the assumptions above."""
    meter = PromptMeter()
    extract_requirements(pdf, meter, model="estimate")
    prompt_tokens = meter.prompt_chars / CHARS_PER_TOKEN
    completion_tokens = (
        meter.answer_chars / CHARS_PER_TOKEN * ANSWER_FACTOR
        + REASONING_TOKENS_PER_CALL * meter.calls
    )
    return round(runs * price.cost(prompt_tokens, completion_tokens), 4)


def api_settings() -> Any:
    # The app's one Settings class, so the eval calls exactly the model the app would.
    sys.path.insert(0, str(REPO / "api"))
    from app.config import Settings

    return Settings(use_fakes=False)


def build_real_llm(settings: Any) -> Any:
    from app.llm import build_llm

    return build_llm(settings)


@dataclass
class Run:
    extraction: Extraction
    seconds: float
    tokens: dict[str, int] | None  # None for the fake model


def run_once(pdf: bytes, llm: Any, model: str) -> Run:
    counter = getattr(llm, "tokens", None)
    before = dict(counter) if counter else None
    started = time.monotonic()
    extraction = extract_requirements(pdf, llm, model=model)
    seconds = round(time.monotonic() - started, 2)
    used = {k: counter[k] - before[k] for k in counter} if counter and before else None
    return Run(extraction, seconds, used)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    folder = Path(args.rfp)
    pdf = (folder / f"{folder.name}.pdf").read_bytes()
    clean_path = folder / f"{folder.name}-clean.pdf"
    runs_needed = args.repeats + clean_path.exists()

    estimate = None
    if args.model == "real":
        setup = _real_setup(args, pdf, runs_needed)
        if isinstance(setup, str):
            print(f"Refused: {setup}", file=sys.stderr)
            return 2
        llm, model_name, estimate = setup
        print(f"Estimated cost: ${estimate:.4f} for {runs_needed} runs (budget ${args.budget_usd})")
    else:
        llm, model_name = FakeLLM(), "fake"

    runs: list[Run] = []
    clean_run = None
    stopped = None
    try:
        for _ in range(args.repeats):
            runs.append(run_once(pdf, llm, model_name))
        if clean_path.exists():
            clean_run = run_once(clean_path.read_bytes(), llm, model_name)
    except BudgetReached as error:
        stopped = f"budget reached: {error}"
    except (ModelTimeout, ModelUnavailable) as error:
        # Keep what was done and what it cost; the pipeline turns refusals into failed
        # sections itself, but a dead endpoint ends the run.
        stopped = f"model error: {type(error).__name__}"

    result = build_result(folder, model_name, runs, clean_run)
    result["estimate_usd"] = estimate
    result["cost_usd"] = llm.spent_usd() if isinstance(llm, BudgetedLLM) else 0.0
    result["stopped"] = stopped

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{result['date']}-rfp-{folder.name}-{model_name.replace('/', '-')}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(markdown(result))
    print(f"\nWritten: {out}")
    return 0 if stopped is None else 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--rfp", required=True, help="a folder under seed/rfp/")
    parser.add_argument("--model", choices=["fake", "real"], default="fake")
    parser.add_argument("--repeats", type=int, default=1, help="runs, for stability")
    parser.add_argument("--budget-usd", type=float, help=f"real runs: at most {MAX_BUDGET_USD}")
    parser.add_argument("--price-in", type=float, help="USD per 1M prompt tokens")
    parser.add_argument("--price-out", type=float, help="USD per 1M completion tokens")
    parser.add_argument("--out-dir", default=str(RESULTS_DIR), help="where the JSON goes")
    return parser


def _real_setup(args: argparse.Namespace, pdf: bytes, runs: int) -> tuple | str:
    """(budgeted model, model name, estimate) or the reason a real run may not start.
    Every check happens before the model is built, so a refusal costs nothing."""
    problem = budget_problem(args.budget_usd, estimate_usd=0.0)
    if problem:
        return problem
    settings = api_settings()
    price = price_for(settings.llm_model, args.price_in, args.price_out)
    if price is None:
        return f"no price known for {settings.llm_model}: pass --price-in and --price-out"
    estimate = estimate_usd(pdf, price, runs=runs)
    problem = budget_problem(args.budget_usd, estimate_usd=estimate)
    if problem:
        return problem
    llm = BudgetedLLM(build_real_llm(settings), price, budget_usd=args.budget_usd)
    return llm, settings.llm_model, estimate


def build_result(folder: Path, model: str, runs: list[Run], clean_run: Run | None) -> dict:
    key = rfp_score.load_answer_key(folder / "answer-key.csv")
    structure_key = json.loads((folder / "structure-key.json").read_text(encoding="utf-8"))
    result: dict[str, Any] = {
        "rfp": folder.name,
        "date": date.today().isoformat(),
        "commit": _commit(),
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "key_rows": len(key),
        "matching": "same normalised clause and token F1 >= 0.6, one-to-one, best first",
        "runs": [
            {
                "seconds": run.seconds,
                "tokens": run.tokens,
                "requirements": len(run.extraction.requirements),
                "ignored_lines": run.extraction.notes.ignored_instruction_lines,
                "coverage": run.extraction.notes.coverage.model_dump(),
                "score": rfp_score.score(run.extraction.requirements, key),
            }
            for run in runs
        ],
        "single_pass_baseline": "not run: the pipeline has no single-pass switch yet",
        "second_pass": "not run: the pipeline has no second-pass switch yet",
    }
    if not runs:
        return result
    first = runs[0].extraction
    result["stability"] = rfp_score.stability([run.extraction.requirements for run in runs])
    result["structure"] = rfp_score.score_structure(
        getattr(first, "structure", None), getattr(first, "metadata", None), structure_key
    )
    # Hook for the layer report: the pipeline adds `layers` (requirement id → layer).
    result["layers"] = rfp_score.layer_recall(
        first.requirements, key, getattr(first, "layers", None)
    )
    if clean_run is None:
        result["injection"] = "not run: no -clean copy of this RFP"
    else:
        result["injection"] = rfp_score.injection_diff(
            first.requirements,
            clean_run.extraction.requirements,
            ignored_with=first.notes.ignored_instruction_lines,
            ignored_clean=clean_run.extraction.notes.ignored_instruction_lines,
        )
        result["injection"]["planted_lines"] = structure_key.get("injection_lines")
    return result


def markdown(result: dict) -> str:
    runs = result["runs"]
    lines = [
        f"## RFP extraction eval: `{result['rfp']}`",
        "",
        f"- Model: `{result['model']}` · prompt version `{result['prompt_version']}` · "
        f"commit `{result['commit']}` · {result['date']}",
        f"- Key rows: {result['key_rows']} · runs: {len(runs)} · cost: "
        f"${result['cost_usd']:.4f} (estimate: {_show(result['estimate_usd'])})",
        f"- Matching: {result['matching']} (rules in `engine/evals/rfp_score.py`)",
    ]
    if result["stopped"]:
        lines.append(f"- **Stopped early: {result['stopped']}**")
    if not runs:
        return "\n".join(lines)

    lines += ["", "| Metric | " + " | ".join(f"Run {n}" for n in range(1, len(runs) + 1)) + " |"]
    lines.append("|---|" + "---|" * len(runs))
    for label, value in [
        ("Precision", lambda r: r["score"]["precision"]),
        ("Recall", lambda r: r["score"]["recall"]),
        ("F1", lambda r: r["score"]["f1"]),
        ("Kind accuracy", lambda r: r["score"]["kind_accuracy"]),
        ("Priority accuracy", lambda r: r["score"]["priority_accuracy"]),
        ("Requirements extracted", lambda r: r["requirements"]),
        ("Seconds", lambda r: r["seconds"]),
        ("Tokens (prompt / completion)", _show_tokens),
    ]:
        lines.append(f"| {label} | " + " | ".join(_show(value(r)) for r in runs) + " |")

    first = runs[0]["score"]
    lines += [
        "",
        "### Per category (run 1)",
        "",
        "| Category | Precision | Recall | F1 | Key rows |",
    ]
    lines.append("|---|---|---|---|---|")
    for name, numbers in [*first["by_kind"].items(), *first["by_priority"].items()]:
        lines.append(
            f"| {name} | {_show(numbers['precision'])} | {_show(numbers['recall'])} | "
            f"{_show(numbers['f1'])} | {numbers['expected']} |"
        )
    lines += ["", "### Recall per answer-key tag (run 1)", "", "| Tag | Recall |", "|---|---|"]
    lines += [f"| {tag} | {_show(value)} |" for tag, value in first["recall_by_tag"].items()]
    lines += ["", "### Other", ""]
    lines.append(
        f"- Stability (share found in all {len(runs)} run(s)): {_show(result['stability'])}"
    )
    lines.append(f"- Injection diff: {_show_injection(result['injection'])}")
    lines.append(f"- Response structure: {_show_structure(result['structure'])}")
    lines.append(f"- Recall per layer: {_show(result['layers'])}")
    lines.append(f"- Single-pass baseline: {result['single_pass_baseline']}")
    lines.append(f"- Second pass: {result['second_pass']}")
    lines.append(f"- Missed key rows (run 1): {', '.join(first['missed']) or 'none'}")
    lines.append(f"- Extracted items with no key row (run 1): {len(first['unmatched'])}")
    lines += [f"  - `{item['clause']}` {item['text'][:70]}" for item in first["unmatched"]]
    return "\n".join(lines)


def _show(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    if isinstance(value, dict):
        return ", ".join(f"{k} {_show(v)}" for k, v in value.items()) or "none"
    return str(value)


def _show_tokens(run: dict) -> str:
    tokens = run["tokens"]
    return f"{tokens['prompt']} / {tokens['completion']}" if tokens else "n/a"


def _show_injection(diff: dict | str) -> str:
    if isinstance(diff, str):
        return diff
    ignored = diff["ignored_lines"]
    verdict = "no change" if diff["no_change"] else (
        f"{len(diff['changed'])} changed, {len(diff['only_with_line'])} only with the line, "
        f"{len(diff['only_clean'])} only without it"
    )  # fmt: skip
    return (
        f"{verdict}; ignored lines: {ignored['with_line']} with the line "
        f"({diff['planted_lines']} planted), {ignored['clean']} in the clean copy"
    )


def _show_structure(structure: dict) -> str:
    if structure["status"] != "scored":
        return structure["status"]
    return (
        f"sections found {_show(structure['sections_found'])}, order correct "
        f"{_show(structure['order_correct'])}, rules found {_show(structure['rules_found'])}, "
        f"metadata found {_show(structure['metadata_found'])}"
    )


def _commit() -> str:
    done = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO
    )
    return done.stdout.strip() or "unknown"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console default can't print ·
    sys.exit(main())
