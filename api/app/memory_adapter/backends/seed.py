"""The synthetic evidence set in `seed/evidence/<org>/*.md`, turned into real PDFs.

Each Markdown file has a small front matter block (title, version, doc_date). The files
are rendered to PDF with PyMuPDF so that passages have real pages and positions, the same
as an uploaded PDF. Only headings, paragraphs and "- " bullets are used in these files.
"""

import html
import re
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pymupdf

from app.auth.seed import ALPHA_ID, BETA_ID
from app.config import REPO_ROOT

EVIDENCE_DIR = REPO_ROOT / "seed" / "evidence"
ORG_FOLDERS = {"alpha": ALPHA_ID, "beta": BETA_ID}
CSS = "body {font-family: sans-serif; font-size: 11pt;} h1 {font-size: 20pt;} "
CSS += "h2 {font-size: 15pt;} h3 {font-size: 13pt;}"


@dataclass
class SeedSource:
    org_id: uuid.UUID
    path: Path
    source_id: str  # the file name without "-vN": versions of one source share it
    title: str
    version: int
    doc_date: date
    body: str  # Markdown after the front matter


def load_sources(evidence_dir: Path = EVIDENCE_DIR) -> list[SeedSource]:
    sources = []
    for folder, org_id in ORG_FOLDERS.items():
        for path in sorted((evidence_dir / folder).glob("*.md")):
            meta, body = _front_matter(path.read_text(encoding="utf-8"))
            source_id = re.sub(r"-v\d+$", "", path.stem)
            sources.append(
                SeedSource(
                    org_id=org_id,
                    path=path,
                    source_id=source_id,
                    title=meta["title"],
                    version=int(meta.get("version", 1)),
                    doc_date=date.fromisoformat(meta["doc_date"]),
                    body=body,
                )
            )
    return sources


def render_pdf(markdown: str, pdf_path: Path) -> Path:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    story = pymupdf.Story(html=markdown_to_html(markdown), user_css=CSS)
    writer = pymupdf.DocumentWriter(str(pdf_path))
    page_rect = pymupdf.paper_rect("a4")
    content_rect = page_rect + (56, 56, -56, -56)
    more = True
    while more:
        device = writer.begin_page(page_rect)
        more, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()
    writer.close()
    return pdf_path


def markdown_to_html(markdown: str) -> str:
    parts: list[str] = []
    for chunk in re.split(r"\n\s*\n", markdown.strip()):
        lines = [line.strip() for line in chunk.splitlines()]
        heading = re.match(r"^(#{1,3}) (.*)", lines[0])
        if heading:
            level = len(heading.group(1))
            parts.append(f"<h{level}>{html.escape(heading.group(2))}</h{level}>")
            lines = lines[1:]
        if not lines:
            continue
        if lines[0].startswith("- "):
            items = " ".join(lines).split("- ")[1:]
            parts.append("".join(f"<p>• {html.escape(item.strip())}</p>" for item in items))
        else:
            parts.append(f"<p>{html.escape(' '.join(lines))}</p>")
    return "\n".join(parts)


def _front_matter(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if match is None:
        raise ValueError("seed evidence file has no front matter")
    meta = dict(line.split(": ", 1) for line in match.group(1).splitlines())
    return meta, text[match.end() :]
