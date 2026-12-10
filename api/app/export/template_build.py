"""Build a template's `_brand.yml` (PDF) and `reference.docx` (Word) from its template.json.

The look is written once, in template.json, so Word and PDF always agree:

    "header": "Alpha · Tender response",      # Word page header; null for none
    "style": {
      "primary": "#0B5E6B",                    # headings, header line, links
      "secondary": "#C46A12",
      "text": "#1F2933",
      "body_font": "Arial",
      "heading_font": "Georgia"
    }

Word's starting point is Pandoc's own reference.docx; this changes its theme fonts and
colour, adds the "Quorum Flag" style (MISSING / INPUT NEEDED / DRAFT text), sets A4 pages,
and adds the header and a page-number footer. Run it after changing template.json, and only
for a new template version (from `api/`):

    uv run python -m app.export.template_build ../templates/alpha-tender/v1
"""

import argparse
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from app.config import get_settings
from app.export import templates
from quorum_engine.format_check import find_pandoc

_COLOUR = re.compile(r"#[0-9A-Fa-f]{6}")
_FONT = re.compile(r"[A-Za-z0-9 ]{1,40}")
_FIXED_TIME = (1980, 1, 1, 0, 0, 0)  # the same input always gives the same bytes

_HEADER_REL = "rIdQuorumHeader"
_FOOTER_REL = "rIdQuorumFooter"
_WORD_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PART_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml"
# The watermark is a VML WordArt shape, the same kind Word itself inserts.
_VML_NS = (
    'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"'
)
_WORDART_FORMULAS = (
    "sum #0 0 10800",
    "prod #0 2 1",
    "sum 21600 0 @1",
    "sum 0 0 @2",
    "sum 21600 0 @3",
    "if @0 @3 0",
    "if @0 21600 @1",
    "if @0 0 @2",
    "if @0 @4 21600",
    "mid @5 @6",
    "mid @8 @5",
    "mid @7 @8",
    "mid @6 @7",
    "sum @6 0 @5",
)


def build(folder: Path, pandoc: Path) -> None:
    problems = templates.typst_problems(folder)
    if problems:
        # Refuse before writing anything, so a bad template never gets built files.
        raise ValueError("; ".join(problems))
    info = json.loads((folder / "template.json").read_text(encoding="utf-8"))
    style = _checked_style(info["style"])
    (folder / "_brand.yml").write_text(brand_yml(style), encoding="utf-8", newline="\n")
    (folder / "reference.docx").write_bytes(
        reference_docx(_pandoc_reference(pandoc), style, info.get("header"))
    )


def brand_yml(style: dict[str, str]) -> str:
    lines = [
        "# Built from template.json by app.export.template_build. Do not edit by hand.",
        "color:",
        "  palette:",
        f'    brand-primary: "{style["primary"]}"',
        f'    brand-secondary: "{style["secondary"]}"',
        "  primary: brand-primary",
        "  secondary: brand-secondary",
        f'  foreground: "{style["text"]}"',
        "typography:",
        "  base:",
        f'    family: "{style["body_font"]}"',
        "  headings:",
        f'    family: "{style["heading_font"]}"',
        "    color: primary",
    ]
    return "\n".join(lines) + "\n"


def reference_docx(default: bytes, style: dict[str, str], header: str | None) -> bytes:
    """Pandoc's default reference.docx with this template's look."""
    source = zipfile.ZipFile(io.BytesIO(default))
    # Pandoc's Windows build stores these XML parts with CRLF line ends, its Linux build with
    # LF. Use LF, so the same template.json gives the same reference.docx on every machine.
    parts = {name: _lf_line_ends(name, source.read(name)) for name in source.namelist()}

    parts["word/theme/theme1.xml"] = _theme(parts["word/theme/theme1.xml"].decode(), style)
    parts["word/styles.xml"] = _styles(parts["word/styles.xml"].decode(), style)
    parts["word/document.xml"] = _page_setup(parts["word/document.xml"].decode())
    # Every template has a header part, even with no header text: the DRAFT watermark goes
    # there at render time (`with_watermark`), so Word shows it on every page.
    parts["word/header1.xml"] = _header_xml(header, style["primary"]).encode()
    parts["word/footer1.xml"] = _footer_xml().encode()
    parts["word/_rels/document.xml.rels"] = _add_relationships(
        parts["word/_rels/document.xml.rels"].decode()
    )
    parts["[Content_Types].xml"] = _add_content_types(parts["[Content_Types].xml"].decode())
    return _zip(source.namelist(), parts)


def with_watermark(reference: bytes, text: str) -> bytes:
    """A copy of a built reference.docx whose header carries `text` diagonally across every
    page, like Word's own "DRAFT" watermark. Used for every export that isn't approved."""
    source = zipfile.ZipFile(io.BytesIO(reference))
    parts = {name: source.read(name) for name in source.namelist()}
    if "word/header1.xml" not in parts:
        raise ValueError("reference.docx has no header part: rebuild it with template_build")
    # The watermark paragraph goes first in the header, right after its opening tag.
    start, rest = parts["word/header1.xml"].decode().split("<w:hdr ", 1)
    tag, body = rest.split(">", 1)
    header = f"{start}<w:hdr {tag}>{_watermark_xml(text)}{body}"
    parts["word/header1.xml"] = header.encode()
    return _zip(source.namelist(), parts)


def _zip(order: list[str], parts: dict[str, bytes | str]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target:
        for name in order + sorted(set(parts) - set(order)):
            target.writestr(zipfile.ZipInfo(name, _FIXED_TIME), _as_bytes(parts[name]))
    return output.getvalue()


def _lf_line_ends(name: str, data: bytes) -> bytes:
    if name.endswith((".xml", ".rels")):
        return data.replace(b"\r\n", b"\n")
    return data


def _checked_style(style: dict[str, str]) -> dict[str, str]:
    # The values go into XML and YAML as they are, so allow only plain colours and names.
    for key in ("primary", "secondary", "text"):
        if not _COLOUR.fullmatch(style[key]):
            raise ValueError(f"{key} must be a colour like #0B5E6B")
    for key in ("body_font", "heading_font"):
        if not _FONT.fullmatch(style[key]):
            raise ValueError(f"{key} must be a plain font name")
    return style


def _pandoc_reference(pandoc: Path) -> bytes:
    completed = subprocess.run(
        [str(pandoc), "--print-default-data-file", "reference.docx"],
        capture_output=True,
        check=True,
        timeout=60,
    )
    return completed.stdout


def _replace_once(text: str, pattern: str, new: str) -> str:
    result, count = re.subn(pattern, new, text, count=1)
    if count != 1:
        raise ValueError(f"Pandoc's reference.docx has changed: {pattern!r} not found")
    return result


def _theme(theme: str, style: dict[str, str]) -> bytes:
    theme = _replace_once(
        theme,
        r"(<a:majorFont>\s*<a:latin )[^/]*/>",
        rf'\g<1>typeface="{style["heading_font"]}"/>',
    )
    theme = _replace_once(
        theme,
        r"(<a:minorFont>\s*<a:latin )[^/]*/>",
        rf'\g<1>typeface="{style["body_font"]}"/>',
    )
    theme = _replace_once(
        theme,
        r'(<a:accent1>\s*<a:srgbClr val=")[0-9A-Fa-f]{6}',
        rf"\g<1>{style['primary'][1:]}",
    )
    return theme.encode()


def _styles(styles: str, style: dict[str, str]) -> bytes:
    # Headings and the title use a darker shade of the theme colour; use the exact one.
    styles = re.sub(
        r"<w:color [^>]*w:themeColor=\"accent1\"[^>]*/>",
        f'<w:color w:val="{style["primary"][1:]}" />',
        styles,
    )
    flag = (
        '<w:style w:type="character" w:customStyle="1" w:styleId="QuorumFlag">'
        '<w:name w:val="Quorum Flag" /><w:basedOn w:val="DefaultParagraphFont" />'
        '<w:rPr><w:b /><w:color w:val="7A2E00" />'
        '<w:shd w:val="clear" w:color="auto" w:fill="FFE08A" /></w:rPr></w:style>'
    )
    return _replace_once(styles, r"</w:styles>", flag + "</w:styles>").encode()


def _page_setup(document: str) -> bytes:
    """A4 pages with 2.2 cm side margins, plus the header and footer references."""
    # Pandoc's document.xml already declares the `r:` namespace these use.
    references = (
        f'<w:headerReference w:type="default" r:id="{_HEADER_REL}" />'
        f'<w:footerReference w:type="default" r:id="{_FOOTER_REL}" />'
    )
    page = (
        '<w:pgSz w:w="11906" w:h="16838" />'
        '<w:pgMar w:top="1701" w:right="1247" w:bottom="1418" w:left="1247" '
        'w:header="709" w:footer="709" w:gutter="0" />'
    )
    document = _replace_once(document, r"<w:sectPr>", "<w:sectPr>" + references)
    return _replace_once(document, r"</w:sectPr>", page + "</w:sectPr>").encode()


def _header_xml(text: str | None, primary: str) -> str:
    start = f'<?xml version="1.0" encoding="UTF-8"?><w:hdr {_WORD_NS} {_VML_NS}>'
    if not text:
        return start + "<w:p />" + "</w:hdr>"
    return (
        start + '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="4" '
        f'w:color="{primary[1:]}" /></w:pBdr><w:jc w:val="right" /></w:pPr>'
        f'<w:r><w:rPr><w:color w:val="{primary[1:]}" /><w:sz w:val="18" /></w:rPr>'
        f'<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p></w:hdr>'
    )


def _watermark_xml(text: str) -> str:
    """Word's WordArt watermark: grey text, rotated, centred on the page, behind the text."""
    style = (
        "position:absolute;margin-left:0;margin-top:0;width:470pt;height:90pt;rotation:315;"
        "z-index:-251657216;mso-position-horizontal:center;"
        "mso-position-horizontal-relative:margin;mso-position-vertical:center;"
        "mso-position-vertical-relative:margin"
    )
    return (
        '<w:p><w:pPr><w:spacing w:after="0" /></w:pPr><w:r><w:pict>'
        '<v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" adj="10800" '
        'path="m@7,l@8,m@5,21600l@6,21600e"><v:formulas>'
        + "".join(f'<v:f eqn="{eqn}" />' for eqn in _WORDART_FORMULAS)
        + '</v:formulas><v:path textpathok="t" o:connecttype="custom" '
        'o:connectlocs="@9,0;@10,10800;@11,21600;@12,10800" o:connectangles="270,180,90,0" />'
        '<v:textpath on="t" fitshape="t" /><o:lock v:ext="edit" text="t" shapetype="t" />'
        "</v:shapetype>"
        f'<v:shape id="QuorumWatermark" type="#_x0000_t136" style="{style}" '
        'o:allowincell="f" fillcolor="#d9d9d9" stroked="f"><v:fill opacity=".6" />'
        f'<v:textpath style="font-family:&quot;Arial&quot;;font-size:1pt" '
        f'string="{escape(text, {chr(34): "&quot;"})}" /></v:shape>'
        "</w:pict></w:r></w:p>"
    )


def _footer_xml() -> str:
    def run(inner: str) -> str:
        return f'<w:r><w:rPr><w:sz w:val="16" /></w:rPr>{inner}</w:r>'

    return (
        f'<?xml version="1.0" encoding="UTF-8"?><w:ftr {_WORD_NS}>'
        '<w:p><w:pPr><w:jc w:val="right" /></w:pPr>'
        + run('<w:t xml:space="preserve">Page </w:t>')
        + run('<w:fldChar w:fldCharType="begin" />')
        + run('<w:instrText xml:space="preserve"> PAGE </w:instrText>')
        + run('<w:fldChar w:fldCharType="separate" />')
        + run("<w:t>1</w:t>")
        + run('<w:fldChar w:fldCharType="end" />')
        + "</w:p></w:ftr>"
    )


def _add_relationships(rels: str) -> bytes:
    new = (
        f'<Relationship Type="{_REL_TYPE}/header" Id="{_HEADER_REL}" Target="header1.xml" />'
        f'<Relationship Type="{_REL_TYPE}/footer" Id="{_FOOTER_REL}" Target="footer1.xml" />'
    )
    return _replace_once(rels, r"</Relationships>", new + "</Relationships>").encode()


def _add_content_types(types: str) -> bytes:
    new = (
        f'<Override PartName="/word/header1.xml" ContentType="{_PART_TYPE}.header+xml" />'
        f'<Override PartName="/word/footer1.xml" ContentType="{_PART_TYPE}.footer+xml" />'
    )
    return _replace_once(types, r"</Types>", new + "</Types>").encode()


def _as_bytes(value: bytes | str) -> bytes:
    return value if isinstance(value, bytes) else value.encode()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a template's Word and PDF styles.")
    parser.add_argument("folder", type=Path)
    arguments = parser.parse_args()
    build(arguments.folder, find_pandoc(get_settings().pandoc_path))
    print(f"built {arguments.folder / '_brand.yml'} and {arguments.folder / 'reference.docx'}")


if __name__ == "__main__":
    main()
