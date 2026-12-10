"""Run an engine eval and print its results as Markdown for docs/evals/.

    uv run python engine/evals/run.py drafting               # FakeLLM: free, checks the runner
    uv run python engine/evals/run.py drafting --real        # the model in .env (costs money)
    uv run python engine/evals/run.py drafting --real --repeat 3
    uv run python engine/evals/run.py suggestions            # M10 rewrites, same options

A real run uses the API's settings (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL), so the eval
calls exactly the model the app would. Ask before running it: it is billed (engine-eval
skill). Results are printed only; copy them into a dated notes file, never edit numbers.
"""

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))

import drafting_eval  # noqa: E402
import suggestions_eval  # noqa: E402

from quorum_engine import format_check  # noqa: E402
from quorum_engine.drafting.fake import FakeLLM  # noqa: E402
from quorum_engine.drafting.rewrite import rewrite_prompt_version  # noqa: E402
from quorum_engine.drafting.writer import prompt_version  # noqa: E402
from quorum_engine.llm import LLM  # noqa: E402

# component → (eval module, prompt version of what it measures)
EVALS = {
    "drafting": (drafting_eval, prompt_version),
    "suggestions": (suggestions_eval, rewrite_prompt_version),
}


def real_llm() -> LLM:
    # The app's one Settings class and backend factory, so the eval and the app match.
    sys.path.insert(0, str(REPO / "api"))
    from app.config import Settings
    from app.llm import build_llm

    return build_llm(Settings(use_fakes=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("component", choices=sorted(EVALS))
    parser.add_argument("--real", action="store_true", help="call the configured model")
    parser.add_argument("--repeat", type=int, default=1, help="runs, for a range")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console default can't print ·

    try:
        pandoc = format_check.find_pandoc()
    except format_check.PandocUnavailable:
        pandoc = None
        print("> Pandoc not found: the format check was skipped.\n")

    runs = []
    for _ in range(args.repeat):
        llm = real_llm() if args.real else FakeLLM()
        runs.append((EVALS[args.component][0].run(llm, pandoc), llm))
    print_report(runs, EVALS[args.component][1]())


def print_report(runs: list, prompts: str) -> None:
    llm = runs[0][1]
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO
    ).stdout.strip()
    print(f"- Model: `{getattr(llm, 'model', 'fake')}`")
    print(f"- Prompt version: `{prompts}` · commit `{commit}`")
    print(f"- Runs: {len(runs)} · cases per run: {len(runs[0][0].cases)}")
    print("- Claim checker: citation stand-in (M5 not built)\n")

    all_metrics = [summary.metrics() for summary, _ in runs]
    print("| Metric | " + " | ".join(f"Run {n}" for n in range(1, len(runs) + 1)) + " |")
    print("|---|" + "---|" * len(runs))
    for name in all_metrics[0]:
        print(f"| {name} | " + " | ".join(str(m[name]) for m in all_metrics) + " |")

    tokens = [getattr(run_llm, "tokens", None) for _, run_llm in runs]
    if any(tokens):
        print(
            "\nTokens (prompt / completion) per run: "
            + ", ".join(f"{t['prompt']} / {t['completion']}" for t in tokens if t)
        )

    print("\n## Failing cases")
    for number, (summary, _) in enumerate(runs, start=1):
        failed = [case for case in summary.cases if case.failures]
        if not failed:
            print(f"- Run {number}: none")
        for case in failed:
            print(f"- Run {number}, `{case.name}`: " + "; ".join(case.failures))


if __name__ == "__main__":
    main()
