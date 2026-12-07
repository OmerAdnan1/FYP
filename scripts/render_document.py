"""Render a document folder to Word or PDF by hand.

    uv run python scripts/render_document.py seed/documents/alpha-tender \
        --template alpha-tender@v1 --status draft --to pdf --out out/

The logic lives in quorum_engine.rendering, which the rendering module (M3) reuses.
"""

import argparse
import sys
from pathlib import Path

from quorum_engine import rendering
from quorum_engine.templates import TemplateError

REPO = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a Quorum document folder.")
    parser.add_argument("document", type=Path, help="folder with document.qmd")
    parser.add_argument("--template", default=None, help="for example alpha-tender@v1")
    parser.add_argument("--status", choices=sorted(rendering.STATUSES), default="draft")
    parser.add_argument("--to", choices=sorted(rendering.FORMATS), default="pdf")
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--version-label", help="for example v2")
    parser.add_argument("--commit-sha", help="the 40-character commit SHA")
    parser.add_argument("--quarto", help="path to quarto (default: the one on PATH)")
    parser.add_argument("--templates-dir", type=Path, default=REPO / "templates")
    args = parser.parse_args()

    try:
        output = rendering.render_document(
            args.document,
            templates_dir=args.templates_dir,
            template_id=args.template or template_from_document(args.document),
            status=args.status,
            output_format=args.to,
            out_dir=args.out,
            version_label=args.version_label,
            commit_sha=args.commit_sha,
            quarto=rendering.find_quarto(args.quarto),
        )
    except rendering.RenderError as error:
        print(f"render failed: {error}\n{error.details}", file=sys.stderr)
        return 1
    except (rendering.QuartoUnavailable, TemplateError, ValueError) as error:
        print(f"render failed: {error}", file=sys.stderr)
        return 1
    print(output)
    return 0


def template_from_document(document: Path) -> str:
    """The `template:` line in document.qmd's front matter."""
    for line in (document / "document.qmd").read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("template:"):
            return line.split(":", 1)[1].strip().strip('"')
    raise SystemExit("document.qmd names no template; pass --template")


if __name__ == "__main__":
    sys.exit(main())
