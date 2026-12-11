"""The format check: only the allowed subset of Quarto Markdown gets into a document.

Sections are parsed by Pandoc (the parser Quarto uses) into its JSON syntax tree, and the
tree is walked against an allow-list. Shortcodes are plain text to Pandoc, so they are found
in the source instead. The rules are in docs/plans/modules/documentation-spec.md, section 4.

Document text is data, never code (report rule 6): this check is what keeps code cells, raw
Typst/LaTeX/HTML, outside pictures and settings changes out of every document.
"""

import json
import os
import re
import secrets
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# Pandoc's Markdown, with HTML tags kept as raw HTML (so they are rejected, not turned into
# divs and spans) and only the ids people wrote (so cross-references can be checked).
READER = "markdown-native_divs-native_spans-auto_identifiers"
TIMEOUT_SECONDS = 30

CROSS_REF_PREFIXES = ("sec-", "fig-", "tbl-", "eq-")
CALLOUTS = {
    "callout-note",
    "callout-tip",
    "callout-warning",
    "callout-important",
    "callout-caution",
}
LINK_PREFIXES = ("https://", "http://", "mailto:", "#")

# A fenced block whose info string starts with `{name}` is a Quarto code cell. `{=html}` is
# a raw block, which the tree check reports.
_CODE_CELL_FENCE = re.compile(r"^[ \t]*(?:`{3,}|~{3,})[ \t]*\{+[ \t]*[A-Za-z]", re.MULTILINE)
# An inline code cell is `{python} 1 + 1`.
_INLINE_CODE_CELL = re.compile(r"^\{+[ \t]*[A-Za-z]")
_SHORTCODE_START = re.compile(r"\{\{[<%]\s*([^\s>%}]*)")
_SHORTCODE_FORMS = {
    "pagebreak": (re.compile(r"\{\{<\s*pagebreak\s*>\}\}"), "{{< pagebreak >}}"),
    "gap": (re.compile(r'\{\{<\s*gap\s+"[^"\n]{1,500}"\s*>\}\}'), '{{< gap "what is missing" >}}'),
    "input": (
        re.compile(r"\{\{<\s*input\s+[a-z][a-z0-9_]{0,63}\s*>\}\}"),
        "{{< input price_per_seat >}}",
    ),
}
_EQUATION_ID = re.compile(r"\{#(eq-[A-Za-z0-9_-]+)\}")
# Relative to document.qmd: Quarto pastes each section into it, so `../` would point
# outside the document.
_ASSET_SOURCE = re.compile(r"^assets/([A-Za-z0-9][A-Za-z0-9._-]*)$")
_URL = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|//)")

# Where the Quarto installer puts Pandoc on Windows, for terminals opened before the install.
_WINDOWS_QUARTO_PANDOC = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Quarto/bin/tools/pandoc.exe"
)


class PandocUnavailable(Exception):
    """Pandoc is missing or failed. The check cannot say yes or no, so nothing is saved."""


@dataclass(frozen=True)
class Section:
    key: str
    source: str


@dataclass(frozen=True)
class Problem:
    section: str | None  # section key, or None when it is about the whole document
    message: str


def find_pandoc(configured: Path | None = None) -> Path:
    """The configured Pandoc, else the one bundled with Quarto, else the one on PATH.

    Quarto's own Pandoc comes before PATH so the format check parses exactly as the
    renderer does (ADR-0006): an older system Pandoc rejected valid documents.
    """
    candidates = []
    if configured:
        candidates.append(Path(configured))
    if quarto := shutil.which("quarto"):
        tools = Path(quarto).resolve().parent / "tools"
        candidates += [
            tools / "pandoc.exe",
            tools / "x86_64" / "pandoc",
            tools / "aarch64" / "pandoc",
        ]
    candidates.append(_WINDOWS_QUARTO_PANDOC)
    if on_path := shutil.which("pandoc"):
        candidates.append(Path(on_path))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise PandocUnavailable("Pandoc not found: install Quarto or set PANDOC_PATH.")


def check(
    sections: list[Section],
    *,
    assets: set[str],
    pandoc: Path,
    only: set[str] | None = None,
) -> list[Problem]:
    """Problems in the sections (in document order); an empty list means the format is fine.

    `assets` holds the file names in `assets/`. `only` limits the report to some sections
    (a save checks the saved section); None checks everything (submit). Cross-references are
    always resolved against the whole document.
    """
    in_scope = {s.key for s in sections} if only is None else only
    problems: list[Problem] = []
    for section in sections:
        if section.key in in_scope:
            problems += _check_source(section)

    tree, blocks_by_key, leaked = _parse(pandoc, sections)
    problems += [_leak_problem(key) for key in leaked if key in in_scope]
    if tree["meta"]:
        problems.append(
            Problem(
                None,
                "A section contains a settings block (--- … ---). "
                "Document settings are set by Quorum, not in sections.",
            )
        )

    walkers = {}
    for section in sections:
        walker = _Walker(section.key, assets)
        walker.blocks(blocks_by_key.get(section.key, []))
        walkers[section.key] = walker
        if section.key in in_scope:
            problems += [Problem(section.key, message) for message in walker.problems]

    problems += _check_ids(sections, walkers, in_scope)
    return _unique(problems)


# --- source checks (things Pandoc sees as plain text) -------------------------------------


def _check_source(section: Section) -> list[Problem]:
    problems = []
    if _CODE_CELL_FENCE.search(section.source):
        problems.append(
            Problem(
                section.key, "Code cells (```{python}) aren't allowed: nothing in a document runs."
            )
        )
    for start in _SHORTCODE_START.finditer(section.source):
        name = start.group(1)
        if name not in _SHORTCODE_FORMS:
            problems.append(
                Problem(
                    section.key,
                    f"The shortcode {{{{< {name} >}}}} isn't allowed. "
                    "Only gap, input and pagebreak are.",
                )
            )
            continue
        pattern, example = _SHORTCODE_FORMS[name]
        if not pattern.match(section.source, start.start()):
            problems.append(Problem(section.key, f"Write the {name} shortcode as {example}."))
    return problems


# --- parsing ------------------------------------------------------------------------------


def _parse(pandoc: Path, sections: list[Section]) -> tuple[dict, dict[str, list], list[str]]:
    """Parse all sections in one Pandoc run, the way Quarto joins them with includes.

    A marker paragraph follows each section. If a marker is missing, something in that
    section (an unclosed HTML comment, for example) swallowed what came after it.
    Returns the tree, each section's top-level blocks, and the keys of sections that leaked.
    """
    token = secrets.token_hex(8)
    markers = [f"QUORUM{token}END{index}" for index in range(len(sections))]
    text = "".join(
        f"{s.source}\n\n{marker}\n\n" for s, marker in zip(sections, markers, strict=True)
    )
    tree = to_ast(pandoc, text)

    blocks_by_key: dict[str, list] = {}
    leaked: list[str] = []
    expected = 0
    current: list = []
    for block in tree["blocks"]:
        found = _marker_index(block, markers)
        if found is None:
            current.append(block)
            continue
        if found < expected:
            continue  # cannot happen: markers are unique and in order
        if found > expected:
            leaked.append(sections[expected].key)
        blocks_by_key[sections[expected].key] = current
        current = []
        expected = found + 1
    if expected < len(sections):
        leaked.append(sections[expected].key)
        blocks_by_key[sections[expected].key] = current
    return tree, blocks_by_key, leaked


def _marker_index(block: dict, markers: list[str]) -> int | None:
    if block["t"] != "Para" or len(block["c"]) != 1 or block["c"][0]["t"] != "Str":
        return None
    text = block["c"][0]["c"]
    return markers.index(text) if text in markers else None


def to_ast(pandoc: Path, text: str | bytes, reader: str = READER) -> dict:
    """Pandoc's JSON tree for Quorum Markdown, or for a file's bytes in another `reader`
    format such as "docx" (sandboxed, with a timeout)."""
    data = text.encode() if isinstance(text, str) else text
    try:
        result = subprocess.run(
            [str(pandoc), "--sandbox", "-f", reader, "-t", "json"],
            input=data,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
            check=True,
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        # The error names the failure, never the text (report rule 8).
        raise PandocUnavailable(f"Pandoc failed: {type(error).__name__}") from error


def _leak_problem(key: str) -> Problem:
    return Problem(
        key,
        "Something in this section is left open (for example a ::: box without its closing "
        ":::) and swallows the sections after it.",
    )


# --- walking the tree ---------------------------------------------------------------------


@dataclass
class _Walker:
    """Walks one section's blocks: notes problems, the ids it defines and the ids it cites."""

    key: str
    assets: set[str]
    problems: list[str] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)

    def blocks(self, blocks: list) -> None:
        for block in blocks:
            self.block(block)

    def block(self, node: dict) -> None:
        kind, content = node["t"], node.get("c")
        if kind in ("Plain", "Para"):
            self.inlines(content)
        elif kind == "LineBlock":
            for line in content:
                self.inlines(line)
        elif kind == "Header":
            level, attr, inlines = content
            if not 2 <= level <= 4:
                self.problems.append("Use heading levels ## to ####.")
            self.define(attr, "sec-", "Heading ids start with sec- (for example {#sec-timeline}).")
            self.inlines(inlines)
        elif kind == "BlockQuote":
            self.blocks(content)
        elif kind == "BulletList":
            for item in content:
                self.blocks(item)
        elif kind == "OrderedList":
            for item in content[1]:
                self.blocks(item)
        elif kind == "DefinitionList":
            for term, definitions in content:
                self.inlines(term)
                for definition in definitions:
                    self.blocks(definition)
        elif kind == "HorizontalRule":
            pass
        elif kind == "CodeBlock":
            pass  # shown as text, never run (cells are caught in the source check)
        elif kind == "Table":
            self.table(content)
        elif kind == "Figure":
            attr, caption, blocks = content
            self.define(attr, "fig-", "Figure ids start with fig- (for example {#fig-approach}).")
            self.blocks(caption[1])
            self.blocks(blocks)
        elif kind == "Div":
            attr, blocks = content
            if not CALLOUTS & set(attr[1]):
                self.problems.append("Only callout boxes (::: {.callout-note}) are allowed.")
            self.blocks(blocks)
        elif kind == "RawBlock":
            self.problems.append(_raw_message(content[0]))
        else:
            self.problems.append(f"{kind} blocks aren't allowed.")

    def table(self, content: list) -> None:
        attr, caption, _columns, head, bodies, foot = content
        self.define(attr, "tbl-", "Table ids start with tbl- (for example {#tbl-plan}).")
        self.blocks(caption[1])
        rows = head[1] + foot[1]
        for body in bodies:
            rows += body[2] + body[3]
        for row in rows:
            for cell in row[1]:
                self.blocks(cell[4])

    def inlines(self, inlines: list) -> None:
        for inline in inlines:
            self.inline(inline)

    def inline(self, node: dict) -> None:
        kind, content = node["t"], node.get("c")
        if kind in ("Space", "SoftBreak", "LineBreak", "Math"):
            pass
        elif kind == "Str":
            # Quarto gives an equation an id with `$$ … $$ {#eq-x}`; Pandoc leaves it as text.
            self.ids += _EQUATION_ID.findall(content)
        elif kind in (
            "Emph",
            "Strong",
            "Underline",
            "Strikeout",
            "Superscript",
            "Subscript",
            "SmallCaps",
        ):
            self.inlines(content)
        elif kind == "Quoted":
            self.inlines(content[1])
        elif kind == "Cite":
            for citation in content[0]:
                if citation["citationId"].startswith(CROSS_REF_PREFIXES):
                    self.refs.append(citation["citationId"])
        elif kind == "Code":
            if _INLINE_CODE_CELL.match(content[1]):
                self.problems.append(
                    "Code cells (`{python} …`) aren't allowed: nothing in a document runs."
                )
        elif kind == "Link":
            url = content[2][0]
            if not url.startswith(LINK_PREFIXES):
                self.problems.append(
                    f"Links must be web (https://) or email (mailto:) addresses: {url}"
                )
            self.inlines(content[1])
        elif kind == "Image":
            self.image(content[2][0])
            self.inlines(content[1])
        elif kind == "Note":
            self.blocks(content)
        elif kind == "RawInline":
            self.problems.append(_raw_message(content[0]))
        elif kind == "Span":
            self.problems.append("Styled text like [text]{.class} isn't allowed.")
        else:
            self.problems.append(f"{kind} isn't allowed.")

    def image(self, source: str) -> None:
        match = _ASSET_SOURCE.match(source)
        if _URL.match(source):
            self.problems.append(
                f"Upload pictures to the document; web pictures aren't allowed: {source}"
            )
        elif match is None:
            self.problems.append(f"Pictures must come from the assets folder (assets/…): {source}")
        elif match.group(1) not in self.assets:
            self.problems.append(
                f"The picture assets/{match.group(1)} doesn't exist. Upload it first."
            )

    def define(self, attr: list, prefix: str, message: str) -> None:
        identifier = attr[0]
        if not identifier:
            return
        if not identifier.startswith(prefix):
            self.problems.append(message)
        self.ids.append(identifier)


def _raw_message(raw_format: str) -> str:
    if raw_format == "html":
        return "HTML isn't allowed. Use Markdown."
    return f"Raw {raw_format} blocks aren't allowed: layout comes from the company template."


def _check_ids(
    sections: list[Section], walkers: dict[str, "_Walker"], in_scope: set[str]
) -> list[Problem]:
    problems = []
    defined_in: dict[str, str] = {}
    for section in sections:
        for identifier in walkers[section.key].ids:
            first = defined_in.setdefault(identifier, section.key)
            if first != section.key or walkers[section.key].ids.count(identifier) > 1:
                blamed = section.key if section.key in in_scope else first
                if blamed in in_scope:
                    problems.append(
                        Problem(blamed, f"The id #{identifier} is used more than once.")
                    )
    for section in sections:
        if section.key not in in_scope:
            continue
        for ref in walkers[section.key].refs:
            if ref not in defined_in:
                problems.append(Problem(section.key, f"@{ref} points to nothing in this document."))
    return problems


def _unique(problems: list[Problem]) -> list[Problem]:
    return list(dict.fromkeys(problems))
