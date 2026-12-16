"""Text extraction for PDF, DOCX, TXT and CSV files, plus file-signature checks."""
from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import docx
import pandas as pd
import pymupdf

from app import config

MAX_CSV_TEXT_ROWS = 10_000


class DocumentError(ValueError):
    """Raised for user-facing problems: bad content, unsupported format, unreadable file."""


@dataclass
class ExtractionResult:
    text: str
    page_count: int | None = None
    warnings: list[str] = field(default_factory=list)
    csv_summary: dict | None = None


def verify_signature(extension: str, data: bytes) -> None:
    """Confirm the bytes match the claimed extension so renamed binaries are rejected."""
    if extension == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise DocumentError("File content is not a valid PDF")
    elif extension == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile as exc:
            raise DocumentError("File content is not a valid DOCX package") from exc
        if "word/document.xml" not in names:
            raise DocumentError("DOCX package is missing word/document.xml")
    elif extension in (".txt", ".csv"):
        if b"\x00" in data[:8192]:
            raise DocumentError("File appears to be binary rather than text")
    else:
        raise DocumentError(f"Unsupported file type '{extension}'")


def extract(path: Path, extension: str) -> ExtractionResult:
    if extension == ".pdf":
        return _extract_pdf(path)
    if extension == ".docx":
        return _extract_docx(path)
    if extension == ".txt":
        return ExtractionResult(text=_read_text(path))
    if extension == ".csv":
        return _extract_csv(path)
    raise DocumentError(f"Unsupported file type '{extension}'")


def _ocr_page(page: "pymupdf.Page") -> str | None:
    """Best-effort OCR. Returns None when OCR is disabled or Tesseract is not installed."""
    if config.OCR_MODE == "off":
        return None
    try:
        import pytesseract
        from PIL import Image

        pix = page.get_pixmap(dpi=200, alpha=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        return pytesseract.image_to_string(image).strip() or None
    except Exception:
        return None


def _extract_pdf(path: Path) -> ExtractionResult:
    warnings: list[str] = []
    pages: list[str] = []
    empty_pages: list[int] = []
    ocr_pages = 0
    with pymupdf.open(str(path)) as pdf:
        if pdf.is_encrypted or pdf.needs_pass:
            raise DocumentError("Password-protected PDFs are not supported")
        for number, page in enumerate(pdf, start=1):
            text = page.get_text("text").strip()
            if not text:
                ocr_text = _ocr_page(page)
                if ocr_text:
                    text = ocr_text
                    ocr_pages += 1
                else:
                    empty_pages.append(number)
            if text:
                pages.append(text)
        page_count = pdf.page_count
    if ocr_pages:
        warnings.append(f"OCR was applied to {ocr_pages} scanned page(s)")
    if empty_pages:
        shown = ", ".join(str(n) for n in empty_pages[:10])
        more = "" if len(empty_pages) <= 10 else f" and {len(empty_pages) - 10} more"
        warnings.append(f"{len(empty_pages)} page(s) had no text layer and were skipped: {shown}{more}")
    return ExtractionResult(text="\n\n".join(pages), page_count=page_count, warnings=warnings)


def _extract_docx(path: Path) -> ExtractionResult:
    try:
        document = docx.Document(str(path))
    except Exception as exc:
        raise DocumentError("DOCX file could not be opened") from exc
    parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            line = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if line:
                parts.append(line)
    warnings = [] if parts else ["Document contains no extractable text"]
    return ExtractionResult(text="\n".join(parts), warnings=warnings)


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _extract_csv(path: Path) -> ExtractionResult:
    try:
        frame = pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
            encoding_errors="replace",
            on_bad_lines="skip",
        )
    except pd.errors.EmptyDataError as exc:
        raise DocumentError("CSV file is empty") from exc
    except pd.errors.ParserError as exc:
        raise DocumentError("CSV file could not be parsed") from exc

    columns = [str(c).strip() for c in frame.columns]
    if not columns or all(c == "" for c in columns):
        raise DocumentError("CSV file has no header row")

    lines = [f"Columns: {', '.join(columns)}", f"Rows: {len(frame)}"]
    for _, row in frame.head(MAX_CSV_TEXT_ROWS).iterrows():
        lines.append("; ".join(f"{c}: {v}" for c, v in zip(columns, row.tolist()) if str(v).strip()))

    empty_cells = int((frame == "").sum().sum())
    warnings: list[str] = []
    if len(set(columns)) != len(columns):
        warnings.append("CSV contains duplicate column names")
    if empty_cells:
        warnings.append(f"CSV contains {empty_cells} empty cell(s)")
    summary = {
        "columns": columns,
        "row_count": int(len(frame)),
        "column_count": len(columns),
        "empty_cells": empty_cells,
    }
    return ExtractionResult(text="\n".join(lines), warnings=warnings, csv_summary=summary)
