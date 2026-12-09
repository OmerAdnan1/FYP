"""The files inside a document repo (spec section 3) and the small parsers for them.

    document.qmd          front matter + one include line per section, in order
    sections/<key>.qmd    one file per section; the key is stable for the section's life
    data/inputs.json      attributed inputs (prices, dates) supplied by people
    _quarto.yml           render settings; code execution is always off

Quorum writes `document.qmd` itself, so the include lines are the section order.
"""

import json
import re
import secrets

DOCUMENT_FILE = "document.qmd"
INPUTS_FILE = "data/inputs.json"

_KEY_PATTERN = re.compile(r"s-[0-9a-f]{8}")
_INCLUDE_PATTERN = re.compile(rb"^\{\{< include sections/(s-[0-9a-f]{8})\.qmd >\}\}\s*$", re.M)
_HEADING_PATTERN = re.compile(r"^#{1,6}\s+(.+?)\s*(\{#[^}]*\})?\s*$", re.M)
_GAP_PATTERN = re.compile(rb"\{\{<\s*gap\b")
_INPUT_PATTERN = re.compile(rb"\{\{<\s*input\s+([a-z][a-z0-9_]{0,63})\s*>\}\}")
INPUT_KEY_PATTERN = r"^[a-z][a-z0-9_]{0,63}$"
_DOCUMENT_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}")
_SHORTCODE_START = re.compile(rb"\{\{[<%]")
# The only top-level keys Quorum writes in document.qmd's front matter.
FRONT_MATTER_KEYS = {"title", "subtitle", "quorum", "toc", "number-sections"}

_QUARTO_YML = b"""\
project:
  type: default
execute:
  enabled: false
format:
  docx: default
  typst: default
"""


def starter_files(*, title: str, document_type: str, template_ref: str) -> dict[str, bytes]:
    """Files for a new document with one empty section. `template_ref` is recorded in the
    front matter for people reading the repo; the database row is what rendering uses."""
    if not _DOCUMENT_TYPE_PATTERN.fullmatch(document_type):
        raise ValueError("document_type must be a lowercase slug like 'tender_response'")
    key, section = new_section("Introduction")
    # json.dumps gives a double-quoted string that is also valid YAML, so any title is safe.
    front_matter = (
        "---\n"
        f"title: {json.dumps(title)}\n"
        "quorum:\n"
        f"  document_type: {document_type}\n"
        f"  template: {template_ref}\n"
        "toc: true\n"
        "number-sections: true\n"
        "---\n"
    ).encode()
    return {
        DOCUMENT_FILE: with_order(front_matter, [key]),
        f"sections/{key}.qmd": section,
        INPUTS_FILE: b"{}\n",
        "_quarto.yml": _QUARTO_YML,
    }


def section_path(key: str) -> str:
    return f"sections/{key}.qmd"


def is_section_key(key: str) -> bool:
    return bool(_KEY_PATTERN.fullmatch(key))


def new_section(title: str) -> tuple[str, bytes]:
    """A fresh section key and its starting source: a heading with a cross-reference id."""
    key = f"s-{secrets.token_hex(4)}"
    heading_id = f"sec-{key.removeprefix('s-')}"
    return key, f"## {title} {{#{heading_id}}}\n".encode()


def section_order(document: bytes) -> list[str]:
    return [match.decode() for match in _INCLUDE_PATTERN.findall(document)]


def with_order(document: bytes, keys: list[str]) -> bytes:
    """`document.qmd` with its include lines replaced by `keys`, front matter unchanged."""
    front_matter = _front_matter(document)
    includes = b"\n".join(f"{{{{< include sections/{key}.qmd >}}}}\n".encode() for key in keys)
    return front_matter + b"\n" + includes


def section_title(source: bytes) -> str:
    match = _HEADING_PATTERN.search(source.decode("utf-8", errors="replace"))
    return match.group(1) if match else "Untitled section"


def count_gaps(sources: list[bytes]) -> int:
    return sum(len(_GAP_PATTERN.findall(source)) for source in sources)


def input_keys(sources: list[bytes]) -> set[str]:
    """The keys of every `{{< input key >}}` in these section sources."""
    return {key.decode() for source in sources for key in _INPUT_PATTERN.findall(source)}


def document_problems(document: bytes) -> list[str]:
    """Why `document.qmd` is not the shape Quorum writes, or [] if it is.

    The format check only reads sections, so this guards the rest before a render: a
    `filters:` key would make Quarto run Lua code, a shortcode would be expanded (like
    `{{< env SECRET >}}`), and any body line other than a section include could pull in
    an outside file.
    """
    try:
        front_matter = _front_matter(document)
    except ValueError:
        return ["document.qmd has no front matter"]
    problems = []
    for line in front_matter.decode("utf-8", errors="replace").splitlines()[1:-1]:
        if line[:1] in (" ", "") or line.startswith("#"):
            continue  # nested value, blank line or comment
        key = line.split(":", 1)[0]
        if key not in FRONT_MATTER_KEYS:
            problems.append(f"front matter key not allowed: {key[:40]}")
    if _SHORTCODE_START.search(front_matter):
        problems.append("front matter contains a shortcode")
    body = document[len(front_matter) :]
    for line in body.splitlines():
        if line.strip() and not _INCLUDE_PATTERN.fullmatch(line):
            problems.append("document.qmd has a line that is not a section include")
            break
    return problems


def _front_matter(document: bytes) -> bytes:
    """The `---` … `---` block at the top, including its closing line."""
    if not document.startswith(b"---\n"):
        raise ValueError("document.qmd has no front matter")
    end = document.index(b"\n---\n", 3) + len(b"\n---\n")
    return document[:end]
