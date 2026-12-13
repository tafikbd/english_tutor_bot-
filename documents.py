"""Turn the AI's light Markdown into PDF, DOCX or TXT files."""
from __future__ import annotations

import logging
import re
import threading
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, Preformatted, SimpleDocTemplate, Spacer, TableStyle

from intent import has_bengali

log = logging.getLogger("documents")
FONT_FILES = {
    "Latin": "NotoSans-Regular.ttf",
    "Latin-Bold": "NotoSans-Bold.ttf",
    "Bengali": "NotoSansBengali-Regular.ttf",
    "Bengali-Bold": "NotoSansBengali-Bold.ttf",
}
_PDF_LOCK = threading.Lock()
_fonts: set[str] = set()
_shaping = False
# Bengali letters plus the danda and joiners that must stay in the same font run.
_BN_RUN = re.compile(r"([ঀ-৿।॥‌‍]+(?:[ ]+[ঀ-৿।॥‌‍]+)*)")


class FontError(Exception):
    pass


def register_fonts(font_dir: Path) -> None:
    global _shaping
    for name, filename in FONT_FILES.items():
        path = font_dir / filename
        try:
            pdfmetrics.registerFont(TTFont(name, str(path)))
            _fonts.add(name)
        except Exception as exc:
            log.error("Font %s not loaded from %s: %s (run download_fonts.py)", name, path, exc)
    for family in ("Latin", "Bengali"):
        if family in _fonts and f"{family}-Bold" in _fonts:
            pdfmetrics.registerFontFamily(family, normal=family, bold=f"{family}-Bold",
                                          italic=family, boldItalic=f"{family}-Bold")
    try:
        import uharfbuzz  # noqa: F401  needed to join Bengali letters correctly
        _shaping = True
    except ImportError:
        log.error("uharfbuzz is not installed: Bengali PDF output is disabled")


def fonts_status() -> str:
    return f"{len(_fonts)}/4 fonts, Bengali shaping {'on' if _shaping else 'off'}"


def parse_blocks(markdown: str) -> list[tuple[str, object]]:
    blocks: list[tuple[str, object]] = []
    lines = markdown.replace("\r", "").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            blocks.append(("code", "\n".join(code)))
        elif stripped.startswith("|") and stripped.endswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                blocks.append(("table", rows))
            continue
        elif m := re.match(r"(#{1,4})\s+(.*)", stripped):
            blocks.append((f"h{min(len(m[1]), 3)}", m[2]))
        elif m := re.match(r"[-*•]\s+(.*)", stripped):
            blocks.append(("bullet", m[1]))
        elif m := re.match(r"([0-9০-৯]{1,3}[.)])\s+(.*)", stripped):
            blocks.append(("number", (m[1], m[2])))
        elif stripped and not re.fullmatch(r"[-*_]{3,}", stripped):
            blocks.append(("para", stripped))
        i += 1
    return blocks


def plain(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*|__(.+?)__|`([^`]+)`",
                  lambda m: m[1] or m[2] or m[3], text)


def title_of(markdown: str, fallback: str) -> str:
    for kind, value in parse_blocks(markdown):
        if kind == "h1":
            return plain(value)
    return fallback


# ---------------------------------------------------------------- PDF

def _markup(text: str) -> str:
    """Escape text, keep **bold**, and switch font for Bengali runs."""
    out = []
    for index, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        pieces = []
        for j, run in enumerate(_BN_RUN.split(part.replace("`", ""))):
            if not run:
                continue
            safe = escape(run)
            pieces.append(f'<font name="Bengali">{safe}</font>' if j % 2 else safe)
        joined = "".join(pieces)
        out.append(f"<b>{joined}</b>" if index % 2 else joined)
    return "".join(out)


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="Latin", fontSize=11, leading=18, spaceAfter=6, shaping=1)
    make = lambda name, **kw: ParagraphStyle(name, parent=base, **kw)
    blue = colors.HexColor("#173f6b")
    return {
        "para": base,
        "h1": make("h1", fontName="Latin-Bold", fontSize=20, leading=30, alignment=TA_CENTER,
                   textColor=blue, spaceAfter=16),
        "h2": make("h2", fontName="Latin-Bold", fontSize=15, leading=23, textColor=blue,
                   spaceBefore=10, keepWithNext=1),
        "h3": make("h3", fontName="Latin-Bold", fontSize=12.5, leading=20, spaceBefore=6,
                   keepWithNext=1),
        "list": make("list", leftIndent=18, bulletIndent=4, spaceAfter=3),
        "cell": make("cell", fontSize=9.5, leading=15, spaceAfter=0),
        "code": ParagraphStyle("code", fontName="Courier", fontSize=8.5, leading=11,
                               leftIndent=8, spaceAfter=8),
    }


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Latin", 9)
    canvas.setFillColor(colors.grey)
    canvas.drawCentredString(A4[0] / 2, 10 * mm, str(doc.page))
    canvas.restoreState()


def make_pdf(markdown: str, path: Path, title: str) -> None:
    if "Latin" not in _fonts or "Latin-Bold" not in _fonts:
        raise FontError("Latin fonts are missing")
    if has_bengali(markdown) and not (_shaping and {"Bengali", "Bengali-Bold"} <= _fonts):
        raise FontError("Bengali fonts or uharfbuzz are missing")
    with _PDF_LOCK:
        styles = _styles()
        width = A4[0] - 36 * mm
        story = []
        blocks = parse_blocks(markdown)
        if not any(k == "h1" for k, _ in blocks):
            story.append(Paragraph(_markup(title), styles["h1"]))
        for kind, value in blocks:
            if kind in ("h1", "h2", "h3", "para"):
                story.append(Paragraph(_markup(value), styles[kind]))
            elif kind == "bullet":
                story.append(Paragraph(_markup(value), styles["list"], bulletText="•"))
            elif kind == "number":
                label, text = value
                story.append(Paragraph(_markup(f"{label} {text}"), styles["list"]))
            elif kind == "code":
                wrapped = []
                for line in value.split("\n"):
                    wrapped += [line[i:i + 90] for i in range(0, len(line), 90)] or [""]
                text = "\n".join(wrapped)
                if has_bengali(text):  # Courier has no Bengali glyphs
                    story += [Paragraph(_markup(x) or "&nbsp;", styles["cell"]) for x in wrapped]
                else:
                    story.append(Preformatted(text, styles["code"]))
            elif kind == "table":
                cols = max(len(r) for r in value)
                data = [[Paragraph(_markup(c), styles["cell"]) for c in r + [""] * (cols - len(r))]
                        for r in value]
                table = LongTable(data, colWidths=[width / cols] * cols, repeatRows=1)
                table.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#999999")),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                story += [table, Spacer(1, 8)]
        SimpleDocTemplate(
            str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
            topMargin=18 * mm, bottomMargin=18 * mm, title=title, author="Sir English AI",
        ).build(story, onFirstPage=_footer, onLaterPages=_footer)


# ---------------------------------------------------------------- DOCX

def _set_fonts(style, size: float) -> None:
    """Bengali is a 'complex script' in Word and needs its own font and size settings."""
    style.font.name = "Calibri"
    style.font.size = Pt(size)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.get_or_add_rFonts()
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        fonts.attrib.pop(qn(attr), None)
    fonts.set(qn("w:cs"), "Noto Sans Bengali")
    size_cs = OxmlElement("w:szCs")
    size_cs.set(qn("w:val"), str(int(size * 2)))
    rpr.append(size_cs)


def _add_runs(paragraph, text: str, bold: bool = False) -> None:
    for index, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if not part:
            continue
        run = paragraph.add_run(part.replace("`", ""))
        if bold or index % 2:
            run.bold = True
            run.font.cs_bold = True


def _page_number(section) -> None:
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "1"
    run.append(text)
    field.append(run)
    paragraph._p.append(field)


def make_docx(markdown: str, path: Path, title: str) -> None:
    document = Document()
    for name, size in (("Normal", 11), ("Title", 22), ("Heading 1", 16), ("Heading 2", 14),
                       ("Heading 3", 12), ("List Bullet", 11)):
        _set_fonts(document.styles[name], size)
    document.core_properties.title = title[:255]
    blocks = parse_blocks(markdown)
    if not any(k == "h1" for k, _ in blocks):
        document.add_heading(title, 0)
    for kind, value in blocks:
        if kind in ("h1", "h2", "h3"):
            level = {"h1": 0, "h2": 1, "h3": 2}[kind]
            _add_runs(document.add_heading("", level), value)
        elif kind == "para":
            _add_runs(document.add_paragraph(), value)
        elif kind == "bullet":
            _add_runs(document.add_paragraph(style="List Bullet"), value)
        elif kind == "number":
            _add_runs(document.add_paragraph(), f"{value[0]} {value[1]}")
        elif kind == "code":
            run = document.add_paragraph().add_run(value)
            run.font.name = "Courier New"
            run.font.size = Pt(9)
        elif kind == "table":
            cols = max(len(r) for r in value)
            table = document.add_table(rows=len(value), cols=cols, style="Table Grid")
            for r, row in enumerate(value):
                for c, cell in enumerate(row):
                    _add_runs(table.rows[r].cells[c].paragraphs[0], cell, bold=r == 0)
    _page_number(document.sections[0])
    document.save(str(path))


def make_txt(markdown: str, path: Path, title: str) -> None:
    lines = []
    for kind, value in parse_blocks(markdown):
        if kind in ("h1", "h2", "h3"):
            lines += ["", plain(value), ("=" if kind == "h1" else "-") * min(len(value), 40)]
        elif kind == "bullet":
            lines.append("• " + plain(value))
        elif kind == "number":
            lines.append(f"{value[0]} {plain(value[1])}")
        elif kind == "table":
            lines += [" | ".join(plain(c) for c in row) for row in value]
        elif kind == "code":
            lines += ["", value, ""]
        else:
            lines += [plain(value), ""]
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8-sig")


MAKERS = {"pdf": make_pdf, "docx": make_docx, "txt": make_txt}
