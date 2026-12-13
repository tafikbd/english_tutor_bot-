"""Safe file reading, chunking and keyword retrieval. Uploaded files are never executed."""
from __future__ import annotations

import csv
import io
import math
import re
import threading
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import docx
import openpyxl
import pypdfium2 as pdfium
from PIL import Image

import texts
from ai import estimate_tokens

TEXT_EXT = {".txt", ".md", ".markdown"}
DOC_EXT = TEXT_EXT | {".pdf", ".docx", ".xlsx", ".csv"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_EXT = {".flac", ".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".ogg", ".oga", ".opus", ".wav", ".webm"}

MAX_CHARS = 600_000
MAX_UNZIPPED = 80 * 1024 * 1024
PDF_LOCK = threading.Lock()  # PDFium is not thread safe
Image.MAX_IMAGE_PIXELS = 40_000_000


class FileError(Exception):
    pass


@dataclass
class Extracted:
    text: str
    scanned_pages: list[int] = field(default_factory=list)  # zero based, need OCR
    notes: list[str] = field(default_factory=list)


def safe_name(name: str, default: str = "file") -> str:
    name = Path((name or "").replace("\\", "/")).name
    name = re.sub(r"[^\wঀ-৿.\- ]+", "_", name).strip(" .")
    return name[-80:] or default


def _check_zip(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                raise FileError("archive expands too large")
    except zipfile.BadZipFile as exc:
        raise FileError("not a valid Office file") from exc


def _decode(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    if b"\x00" in raw[:4096]:
        raise FileError("binary data in a text file")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _pdf(path: Path, max_pages: int, force_ocr: bool) -> Extracted:
    with path.open("rb") as handle:
        if b"%PDF-" not in handle.read(1024):
            raise FileError("not a PDF")
    pages, scanned, notes = [], [], []
    with PDF_LOCK:
        pdf = pdfium.PdfDocument(path)
        try:
            total = len(pdf)
            for i in range(min(total, max_pages)):
                page = pdf[i]
                textpage = page.get_textpage()
                text = textpage.get_text_bounded().replace("\r", "").strip()
                textpage.close()
                page.close()
                if force_ocr or len(text) < 25:
                    scanned.append(i)
                    text = "" if force_ocr else text
                pages.append(f"[Page {i + 1}]\n{text}" if text else "")
        finally:
            pdf.close()
    if total > max_pages:
        notes.append(texts.NOTE_PAGES.format(total=total, max=max_pages))
    return Extracted("\n\n".join(p for p in pages if p), scanned, notes)


def render_pdf_page(path: Path, index: int) -> bytes:
    with PDF_LOCK:
        pdf = pdfium.PdfDocument(path)
        try:
            page = pdf[index]
            width, height = page.get_size()
            scale = min(2.0, 1800 / max(width, height))
            image = page.render(scale=scale).to_pil()
            page.close()
        finally:
            pdf.close()
    return to_jpeg(image)


def to_jpeg(source) -> bytes:
    """Accepts a path or PIL image; returns a modest JPEG suitable for the vision model."""
    try:
        image = source if isinstance(source, Image.Image) else Image.open(source)
        image = image.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise FileError("invalid image") from exc
    image.thumbnail((1800, 1800))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()


def _docx(path: Path) -> Extracted:
    _check_zip(path)
    document = docx.Document(str(path))
    parts = []
    for block in document.iter_inner_content():  # paragraphs and tables in reading order
        if hasattr(block, "rows"):
            parts += [" | ".join(c.text.strip() for c in row.cells) for row in block.rows]
        elif block.text.strip():
            parts.append(block.text)
    return Extracted("\n".join(parts))


def _table_report(title: str, rows) -> str:
    """Row dump plus statistics computed in Python, so totals are not guessed by the AI."""
    header, lines, stats, count, size = None, [], {}, 0, 0
    for row in rows:
        cells = ["" if v is None else str(v).strip() for v in row]
        if not any(cells):
            continue
        if header is None:
            header = cells
            continue
        count += 1
        if size < 200_000:
            lines.append(" | ".join(cells))
            size += len(lines[-1])
        for i, value in enumerate(cells):
            try:
                number = float(value.replace(",", ""))
            except ValueError:
                continue
            if not math.isfinite(number):
                continue
            s = stats.setdefault(i, [0, 0.0, number, number])
            s[0] += 1
            s[1] += number
            s[2] = min(s[2], number)
            s[3] = max(s[3], number)
    if header is None:
        return ""
    out = [f"## {title}", f"Data rows: {count}", "Columns: " + " | ".join(header)]
    for i, (n, total, low, high) in sorted(stats.items()):
        name = header[i] if i < len(header) else f"column {i + 1}"
        out.append(f"Computed for '{name}': numeric values={n}, sum={total:.10g}, "
                   f"average={total / n:.10g}, min={low:.10g}, max={high:.10g}")
    out.append("Rows:")
    out += lines
    if len(lines) < count:
        out.append(f"[Only the first {len(lines)} rows are listed; statistics cover all {count}.]")
    return "\n".join(out)


def _xlsx(path: Path) -> Extracted:
    _check_zip(path)
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = [_table_report(f"Sheet: {ws.title}", ws.iter_rows(values_only=True))
                  for ws in book.worksheets]
    finally:
        book.close()
    return Extracted("\n\n".join(s for s in sheets if s))


def extract(path: Path, ext: str, max_pages: int, force_ocr: bool = False) -> Extracted:
    """Blocking. Call through asyncio.to_thread."""
    try:
        if ext == ".pdf":
            result = _pdf(path, max_pages, force_ocr)
        elif ext == ".docx":
            result = _docx(path)
        elif ext == ".xlsx":
            result = _xlsx(path)
        elif ext == ".csv":
            text = _decode(path.read_bytes())
            try:
                dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            result = Extracted(_table_report("CSV", csv.reader(io.StringIO(text, newline=""), dialect)))
        elif ext in TEXT_EXT:
            result = Extracted(_decode(path.read_bytes()))
        else:
            raise FileError("unsupported type")
    except FileError:
        raise
    except Exception as exc:  # parsers raise many different types on damaged files
        raise FileError(f"{type(exc).__name__}: {exc}") from exc
    if len(result.text) > MAX_CHARS:
        result.text = result.text[:MAX_CHARS]
        result.notes.append(texts.NOTE_CHARS.format(n=MAX_CHARS))
    return result


def chunk_text(text: str, max_tokens: int) -> list[str]:
    chunks, current, size = [], [], 0
    for line in text.split("\n"):
        pieces = [line]
        if estimate_tokens(line) > max_tokens:
            step = max(int(max_tokens * 1.1), 200)
            pieces = [line[i:i + step] for i in range(0, len(line), step)]
        for piece in pieces:
            cost = estimate_tokens(piece)
            if current and size + cost > max_tokens:
                chunks.append("\n".join(current))
                current, size = [], 0
            current.append(piece)
            size += cost
    if current:
        chunks.append("\n".join(current))
    return [c for c in chunks if c.strip()]


def _words(text: str) -> list[str]:
    # Python's \w splits Bengali at vowel signs, so the whole Bengali block is listed.
    return re.findall(r"[a-z0-9]+|[ঀ-৿]+", text.lower())


def rank_chunks(chunks: list[str], query: str) -> list[tuple[int, float]]:
    """BM25 ranking: (chunk index, score), best first."""
    docs = [Counter(_words(c)) for c in chunks]
    average = sum(sum(d.values()) for d in docs) / max(len(docs), 1) or 1
    terms = set(_words(query))
    df = {t: sum(1 for d in docs if t in d) for t in terms}
    scored = []
    for i, d in enumerate(docs):
        length = sum(d.values())
        score = 0.0
        for t in terms:
            if d[t]:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * length / average))
        scored.append((i, score))
    return sorted(scored, key=lambda x: (-x[1], x[0]))


def select_chunks(chunks: list[str], query: str, budget: int) -> list[int]:
    chosen, used = [], 0
    for index, _ in rank_chunks(chunks, query):
        cost = estimate_tokens(chunks[index])
        if used + cost <= budget:
            chosen.append(index)
            used += cost
    return sorted(chosen)
