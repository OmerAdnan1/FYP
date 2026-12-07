"""Build a template's Word reference documents from its template.toml.

    uv run python scripts/build_reference_docs.py templates/alpha-tender/v1

Writes reference.docx and reference-draft.docx (the same plus a "DRAFT, NOT APPROVED"
watermark) into the template folder. It starts from Pandoc's default reference.docx
(through Quarto, so it matches the pinned Pandoc) and changes only:
- the Office theme: heading and body fonts, accent and link colours;
- the Quorum Gap, Quorum Input Needed and Quorum Fingerprint styles;
- an A4 page with a header (company name) and a footer (page number).

Only a template author runs this, when a new template version is made. Output is
byte-for-byte repeatable, so a rerun shows no Git change unless the settings changed.
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

WATERMARK_TEXT = "DRAFT, NOT APPROVED"
HEX_COLOUR = re.compile(r"[0-9A-Fa-f]{6}")
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)

HEADER_REL_ID = "rIdQuorumHeader"
FOOTER_REL_ID = "rIdQuorumFooter"
RELS_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

QUORUM_STYLES = """
  <w:style w:type="paragraph" w:customStyle="1" w:styleId="QuorumGap">
    <w:name w:val="Quorum Gap" />
    <w:basedOn w:val="BodyText" />
    <w:qFormat />
    <w:pPr>
      <w:pBdr><w:left w:val="single" w:sz="24" w:space="8" w:color="C92A2A" /></w:pBdr>
      <w:shd w:val="clear" w:color="auto" w:fill="FDE2E1" />
      <w:ind w:left="170" w:right="170" />
    </w:pPr>
    <w:rPr><w:b /><w:color w:val="8B1A1A" /></w:rPr>
  </w:style>
  <w:style w:type="character" w:customStyle="1" w:styleId="QuorumInputNeeded">
    <w:name w:val="Quorum Input Needed" />
    <w:qFormat />
    <w:rPr>
      <w:b /><w:color w:val="7A4F00" />
      <w:shd w:val="clear" w:color="auto" w:fill="FFF3BF" />
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:customStyle="1" w:styleId="QuorumFingerprint">
    <w:name w:val="Quorum Fingerprint" />
    <w:basedOn w:val="BodyText" />
    <w:pPr><w:spacing w:before="480" /><w:jc w:val="right" /></w:pPr>
    <w:rPr><w:color w:val="666666" /><w:sz w:val="16" /><w:szCs w:val="16" /></w:rPr>
  </w:style>
"""

# Word's own WordArt shape type for text watermarks (shape type 136).
WATERMARK_PARAGRAPH = """
  <w:p>
    <w:pPr><w:pStyle w:val="Header" /></w:pPr>
    <w:r>
      <w:rPr><w:noProof /></w:rPr>
      <w:pict>
        <v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" adj="10800"
          path="m@7,l@8,m@5,21600l@6,21600e">
          <v:formulas>
            <v:f eqn="sum #0 0 10800" /><v:f eqn="prod #0 2 1" />
            <v:f eqn="sum 21600 0 @1" /><v:f eqn="sum 0 0 @2" />
            <v:f eqn="sum 21600 0 @3" /><v:f eqn="if @0 @3 0" />
            <v:f eqn="if @0 21600 @1" /><v:f eqn="if @0 0 @2" />
            <v:f eqn="if @0 @4 21600" /><v:f eqn="mid @5 @6" />
            <v:f eqn="mid @8 @5" /><v:f eqn="mid @7 @8" />
            <v:f eqn="mid @6 @7" /><v:f eqn="sum @6 0 @5" />
          </v:formulas>
          <v:path textpathok="t" o:connecttype="custom"
            o:connectlocs="@9,0;@10,10800;@11,21600;@12,10800"
            o:connectangles="270,180,90,0" />
          <v:textpath on="t" fitshape="t" />
          <o:lock v:ext="edit" text="t" shapetype="t" />
        </v:shapetype>
        <v:shape id="QuorumDraftWatermark" o:spid="_x0000_s2049" type="#_x0000_t136"
          style="position:absolute;margin-left:0;margin-top:0;width:480pt;height:90pt;rotation:315;z-index:-251657216;mso-position-horizontal:center;mso-position-horizontal-relative:margin;mso-position-vertical:center;mso-position-vertical-relative:margin"
          o:allowincell="f" fillcolor="#d9d9d9" stroked="f">
          <v:fill opacity=".6" />
          <v:textpath style="font-family:&quot;{font}&quot;;font-size:1pt" string="{text}" />
        </v:shape>
      </w:pict>
    </w:r>
  </w:p>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("template_folder", type=Path, help="for example templates/alpha-tender/v1")
    parser.add_argument("--quarto", default="quarto", help="the quarto command (default: quarto)")
    args = parser.parse_args()

    settings = read_settings(args.template_folder / "template.toml")
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp) / "default.docx"
        subprocess.run(
            [args.quarto, "pandoc", "-o", str(base), "--print-default-data-file", "reference.docx"],
            check=True,
            timeout=60,
        )
        for name, draft in [("reference.docx", False), ("reference-draft.docx", True)]:
            build(base, args.template_folder / name, settings, draft=draft)
            print(f"wrote {args.template_folder / name}")
    return 0


def read_settings(path: Path) -> dict[str, str]:
    with path.open("rb") as file:
        docx = tomllib.load(file)["docx"]
    for key in ["primary_color", "accent_color"]:
        if not HEX_COLOUR.fullmatch(docx[key]):
            raise SystemExit(f"{path}: {key} must be six hex digits, like 1B365D")
    return {
        "heading_font": docx["heading_font"],
        "body_font": docx["body_font"],
        "primary_color": docx["primary_color"].upper(),
        "accent_color": docx["accent_color"].upper(),
        "header_text": docx.get("header_text", ""),
    }


def build(base: Path, target: Path, settings: dict[str, str], *, draft: bool) -> None:
    with zipfile.ZipFile(base) as source:
        parts = {name: source.read(name) for name in source.namelist()}

    parts["word/theme/theme1.xml"] = patch_theme(parts["word/theme/theme1.xml"].decode(), settings)
    parts["word/styles.xml"] = add_styles(parts["word/styles.xml"].decode())
    parts["word/header1.xml"] = header_xml(settings, draft=draft)
    parts["word/footer1.xml"] = footer_xml()
    parts["word/_rels/document.xml.rels"] = add_relationships(
        parts["word/_rels/document.xml.rels"].decode()
    )
    parts["[Content_Types].xml"] = add_content_types(parts["[Content_Types].xml"].decode())
    parts["word/document.xml"] = patch_section(parts["word/document.xml"].decode())

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as output:
        for name in sorted(parts, key=lambda n: (n != "[Content_Types].xml", n)):
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            output.writestr(info, parts[name])


def replace_once(text: str, pattern: str, replacement: str) -> str:
    new_text, count = re.subn(pattern, replacement, text, count=1, flags=re.DOTALL)
    if count != 1:
        raise SystemExit(f"reference.docx changed shape: pattern not found: {pattern}")
    return new_text


def patch_theme(theme: str, settings: dict[str, str]) -> bytes:
    for slot, colour in [
        ("accent1", settings["primary_color"]),
        ("accent2", settings["accent_color"]),
        ("hlink", settings["accent_color"]),
    ]:
        theme = replace_once(
            theme,
            rf"<a:{slot}>\s*<a:srgbClr val=\"[0-9A-F]{{6}}\"\s*/>",
            f'<a:{slot}><a:srgbClr val="{colour}"/>',
        )
    for slot, font in [("majorFont", "heading_font"), ("minorFont", "body_font")]:
        typeface = escape(settings[font], {'"': "&quot;"})
        theme = replace_once(
            theme,
            rf"<a:{slot}>\s*<a:latin [^>]*/>",
            f'<a:{slot}><a:latin typeface="{typeface}"/>',
        )
    return theme.encode()


def add_styles(styles: str) -> bytes:
    return replace_once(styles, r"</w:styles>\s*$", QUORUM_STYLES + "</w:styles>\n").encode()


def header_xml(settings: dict[str, str], *, draft: bool) -> bytes:
    text = escape(settings["header_text"])
    watermark = ""
    if draft:
        watermark = WATERMARK_PARAGRAPH.replace("{text}", WATERMARK_TEXT).replace(
            "{font}", escape(settings["heading_font"], {'"': "&quot;"})
        )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:hdr xmlns:w="{WORD_NS}" xmlns:r="{RELS_NS}"
  xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
{watermark}
  <w:p>
    <w:pPr><w:pStyle w:val="Header" /><w:jc w:val="right" /></w:pPr>
    <w:r>
      <w:rPr><w:b /><w:color w:val="{settings["primary_color"]}" /></w:rPr>
      <w:t xml:space="preserve">{text}</w:t>
    </w:r>
  </w:p>
</w:hdr>
""".encode()


def footer_xml() -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="{WORD_NS}" xmlns:r="{RELS_NS}">
  <w:p>
    <w:pPr><w:pStyle w:val="Footer" /><w:jc w:val="center" /></w:pPr>
    <w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>
  </w:p>
</w:ftr>
""".encode()


def add_relationships(rels: str) -> bytes:
    base = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    new = (
        f'<Relationship Id="{HEADER_REL_ID}" Type="{base}/header" Target="header1.xml" />'
        f'<Relationship Id="{FOOTER_REL_ID}" Type="{base}/footer" Target="footer1.xml" />'
    )
    return replace_once(rels, r"</Relationships>", new + "</Relationships>").encode()


def add_content_types(types: str) -> bytes:
    word = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    new = (
        f'<Override PartName="/word/header1.xml" ContentType="{word}.header+xml" />'
        f'<Override PartName="/word/footer1.xml" ContentType="{word}.footer+xml" />'
    )
    return replace_once(types, r"</Types>", new + "</Types>").encode()


def patch_section(document: str) -> bytes:
    if f'xmlns:r="{RELS_NS}"' not in document:
        document = replace_once(document, r"<w:document ", f'<w:document xmlns:r="{RELS_NS}" ')
    # Child order matters in Word: header/footer references, footnote settings, page size, margins.
    section = (
        "<w:sectPr>"
        f'<w:headerReference w:type="default" r:id="{HEADER_REL_ID}" />'
        f'<w:footerReference w:type="default" r:id="{FOOTER_REL_ID}" />'
        '<w:footnotePr><w:numRestart w:val="eachSect" /></w:footnotePr>'
        '<w:pgSz w:w="11906" w:h="16838" />'
        '<w:pgMar w:top="1418" w:right="1418" w:bottom="1418" w:left="1418"'
        ' w:header="709" w:footer="709" w:gutter="0" />'
        "</w:sectPr>"
    )
    return replace_once(document, r"<w:sectPr>.*?</w:sectPr>", section).encode()


if __name__ == "__main__":
    if shutil.which("quarto") is None and "--quarto" not in sys.argv:
        raise SystemExit("quarto not found on PATH; pass --quarto <path to quarto>")
    sys.exit(main())
