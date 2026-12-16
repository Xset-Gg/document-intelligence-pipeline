"""End-to-end processing for one document: extract, classify, analyse, validate, index."""
from __future__ import annotations

import logging
import time
from collections import Counter

from app import config, db
from app.classifier import ClassificationResult, classify_document
from app.extractors import DocumentError, extract
from app.rules import extract_clauses, extract_entities, extract_fields
from app.validation import ValidationInput, summarize, validate

logger = logging.getLogger("docintel.pipeline")
CSV_MIN_CLASSIFICATION_CONFIDENCE = 0.75


def log_event(doc_id: str, level: str, stage: str, message: str) -> None:
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO processing_logs (document_id, created_at, level, stage, message) VALUES (?, ?, ?, ?, ?)",
            (doc_id, db.now_iso(), level, stage, message[:1000]),
        )


def _update(doc_id: str, **columns: object) -> None:
    assignments = ", ".join(f"{name} = ?" for name in columns)
    with db.transaction() as conn:
        conn.execute(
            f"UPDATE documents SET {assignments}, updated_at = ? WHERE id = ?",
            (*columns.values(), db.now_iso(), doc_id),
        )


def _fail(doc_id: str, message: str) -> None:
    _update(doc_id, status="failed", stage="failed", error=message[:500])
    log_event(doc_id, "error", "failed", message)


def process_document(doc_id: str) -> None:
    started = time.perf_counter()
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT filename, file_type, size_bytes, stored_name FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
    if row is None:
        logger.warning("Skipping unknown document %s", doc_id)
        return

    _update(doc_id, status="processing", stage="extracting", progress=0.1, error=None)
    log_event(doc_id, "info", "extracting",
              f"Processing started for {row['filename']} ({row['file_type']}, {row['size_bytes']:,} bytes)")
    try:
        path = config.UPLOAD_DIR / row["stored_name"]
        if not path.is_file():
            raise DocumentError("Stored file is missing from the upload directory")

        extraction = extract(path, f".{row['file_type']}")
        for warning in extraction.warnings:
            log_event(doc_id, "warning", "extracting", warning)
        text = extraction.text
        word_count = len(text.split())
        pages = f" from {extraction.page_count} page(s)" if extraction.page_count else ""
        log_event(doc_id, "info", "extracting",
                  f"Extracted {len(text):,} characters and {word_count:,} words{pages}")

        _update(doc_id, stage="classifying", progress=0.45)
        classification = classify_document(text)
        if row["file_type"] == "csv" and classification.confidence < CSV_MIN_CLASSIFICATION_CONFIDENCE:
            # Spreadsheets often mention contract terms in a register. Only trust a strong signal.
            classification = ClassificationResult("unclassified", "Unclassified", 0.0, classification.scores)
        log_event(doc_id, "info", "classifying",
                  f"Classified as {classification.label} (confidence {classification.confidence:.2f})")

        _update(doc_id, stage="extracting_fields", progress=0.6)
        findings = extract_fields(text) + extract_entities(text) + extract_clauses(text)
        counts = Counter(f.category for f in findings)
        log_event(doc_id, "info", "extracting_fields",
                  f"Found {counts['field']} field(s), {counts['entity']} entity/entities, {counts['clause']} clause(s)")

        _update(doc_id, stage="validating", progress=0.8)
        fields = {f.label: f.value for f in findings if f.category == "field"}
        results = validate(ValidationInput(
            file_type=row["file_type"],
            text=text,
            word_count=word_count,
            doc_type=classification.key,
            doc_type_confidence=classification.confidence,
            fields=fields,
            extraction_warnings=extraction.warnings,
            csv_summary=extraction.csv_summary,
        ))
        status = summarize(results)
        for result in results:
            if not result.passed:
                level = "error" if result.severity == "error" else "warning"
                log_event(doc_id, level, "validating", f"{result.rule}: {result.message}")

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        with db.transaction() as conn:
            conn.execute("DELETE FROM extractions WHERE document_id = ?", (doc_id,))
            conn.execute("DELETE FROM validation_results WHERE document_id = ?", (doc_id,))
            conn.executemany(
                "INSERT INTO extractions (document_id, category, label, value, confidence, snippet, char_start, char_end) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (doc_id, f.category, f.label, f.value, round(f.confidence, 3),
                     f.snippet[:400], f.char_start, f.char_end)
                    for f in findings
                ],
            )
            conn.executemany(
                "INSERT INTO validation_results (document_id, rule, severity, passed, message) VALUES (?, ?, ?, ?, ?)",
                [(doc_id, r.rule, r.severity, int(r.passed), r.message) for r in results],
            )
            conn.execute(
                """UPDATE documents SET status = 'completed', stage = 'completed', progress = 1, error = NULL,
                   text = ?, page_count = ?, word_count = ?, char_count = ?, doc_type = ?,
                   doc_type_confidence = ?, validation_status = ?, processed_at = ?, processing_ms = ?,
                   updated_at = ? WHERE id = ?""",
                (text, extraction.page_count, word_count, len(text), classification.key,
                 classification.confidence, status, db.now_iso(), elapsed_ms, db.now_iso(), doc_id),
            )
            if db.fts_enabled:
                conn.execute("DELETE FROM document_fts WHERE document_id = ?", (doc_id,))
                conn.execute(
                    "INSERT INTO document_fts (document_id, filename, body) VALUES (?, ?, ?)",
                    (doc_id, row["filename"], text),
                )
        log_event(doc_id, "info", "completed", f"Processing completed in {elapsed_ms} ms; validation: {status}")
    except DocumentError as exc:
        _fail(doc_id, str(exc))
    except Exception as exc:  # noqa: BLE001 - recorded on the document, never silently dropped
        logger.exception("Processing failed for %s", doc_id)
        _fail(doc_id, f"Unexpected processing error ({exc.__class__.__name__})")
