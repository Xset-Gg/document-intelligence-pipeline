"""Read/write queries used by the API. All SQL that touches documents lives here."""
from __future__ import annotations

import re
from typing import Any

from app import db

SUMMARY_COLUMNS = (
    "d.id, d.filename, d.file_type, d.size_bytes, d.sha256, d.status, d.stage, d.progress, d.error, "
    "d.doc_type, d.doc_type_confidence, d.page_count, d.word_count, d.char_count, d.validation_status, "
    "d.created_at, d.updated_at, d.processed_at, d.processing_ms"
)
SORTS = {
    "newest": "d.created_at DESC",
    "oldest": "d.created_at ASC",
    "name": "d.filename COLLATE NOCASE ASC",
}


def _count(category: str) -> str:
    # Category values are fixed constants in this module, never user input.
    return (f"(SELECT COUNT(*) FROM extractions e WHERE e.document_id = d.id "
            f"AND e.category = '{category}') AS {category}_count")


COUNT_COLUMNS = f"{_count('field')}, {_count('entity')}, {_count('clause')}"


def _like_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row(row: Any) -> dict[str, Any]:
    return dict(row) if row is not None else None


def list_documents(*, status: str | None, doc_type: str | None, query: str | None,
                   sort: str, limit: int, offset: int) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if status:
        clauses.append("d.status = ?")
        params.append(status)
    if doc_type:
        clauses.append("d.doc_type = ?")
        params.append(doc_type)
    if query:
        pattern = f"%{_like_escape(query.strip())}%"
        clauses.append("(d.filename LIKE ? ESCAPE '\\' OR d.text LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db.transaction() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM documents d {where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT {SUMMARY_COLUMNS}, {COUNT_COLUMNS} FROM documents d {where} "
            f"ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def get_document(doc_id: str) -> dict[str, Any] | None:
    with db.transaction() as conn:
        row = conn.execute(
            f"SELECT {SUMMARY_COLUMNS}, {COUNT_COLUMNS} FROM documents d WHERE d.id = ?", (doc_id,)
        ).fetchone()
    return _row(row)


def get_document_by_hash(sha256: str) -> dict[str, Any] | None:
    with db.transaction() as conn:
        row = conn.execute(
            f"SELECT {SUMMARY_COLUMNS}, {COUNT_COLUMNS} FROM documents d WHERE d.sha256 = ?", (sha256,)
        ).fetchone()
    return _row(row)


def get_stored_name(doc_id: str) -> str | None:
    with db.transaction() as conn:
        row = conn.execute("SELECT stored_name FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return row["stored_name"] if row else None


def get_text(doc_id: str) -> dict[str, Any] | None:
    with db.transaction() as conn:
        row = conn.execute("SELECT id, text, char_count FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return _row(row)


def list_extractions(doc_id: str, category: str | None) -> list[dict[str, Any]]:
    sql = ("SELECT id, category, label, value, confidence, snippet, char_start, char_end "
           "FROM extractions WHERE document_id = ?")
    params: list[Any] = [doc_id]
    if category:
        sql += " AND category = ?"
        params.append(category)
    sql += " ORDER BY category, confidence DESC, id"
    with db.transaction() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def list_validation(doc_id: str) -> list[dict[str, Any]]:
    with db.transaction() as conn:
        rows = conn.execute(
            "SELECT id, rule, severity, passed, message FROM validation_results WHERE document_id = ? ORDER BY id",
            (doc_id,),
        ).fetchall()
    return [{**dict(r), "passed": bool(r["passed"])} for r in rows]


def list_logs(doc_id: str, limit: int) -> list[dict[str, Any]]:
    with db.transaction() as conn:
        rows = conn.execute(
            "SELECT id, created_at, level, stage, message FROM processing_logs "
            "WHERE document_id = ? ORDER BY id DESC LIMIT ?",
            (doc_id, limit),
        ).fetchall()
    return [dict(r) for r in reversed(rows)]


def reset_for_reprocess(doc_id: str) -> None:
    with db.transaction() as conn:
        conn.execute("DELETE FROM extractions WHERE document_id = ?", (doc_id,))
        conn.execute("DELETE FROM validation_results WHERE document_id = ?", (doc_id,))
        conn.execute(
            "UPDATE documents SET status = 'queued', stage = 'queued', progress = 0, error = NULL, "
            "updated_at = ? WHERE id = ?",
            (db.now_iso(), doc_id),
        )


def delete_document(doc_id: str) -> str | None:
    """Delete a document and its derived rows. Returns the stored file name so the caller can remove it."""
    with db.transaction() as conn:
        row = conn.execute("SELECT stored_name FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if row is None:
            return None
        if db.fts_enabled:
            conn.execute("DELETE FROM document_fts WHERE document_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        return row["stored_name"]


def search(query: str, limit: int) -> list[dict[str, Any]]:
    """Full-text search over document bodies. Snippet matches are wrapped in [[ and ]] markers."""
    tokens = re.findall(r"\w+", query)
    if not tokens:
        return []
    with db.transaction() as conn:
        if db.fts_enabled:
            match = " ".join(f'"{token}"*' for token in tokens)
            rows = conn.execute(
                """SELECT f.document_id, d.filename, d.doc_type, d.status, d.created_at,
                          snippet(document_fts, 2, '[[', ']]', '…', 24) AS snippet
                   FROM document_fts f JOIN documents d ON d.id = f.document_id
                   WHERE document_fts MATCH ? ORDER BY bm25(document_fts) LIMIT ?""",
                (match, limit),
            ).fetchall()
        else:
            pattern = f"%{_like_escape(' '.join(tokens))}%"
            rows = conn.execute(
                """SELECT d.id AS document_id, d.filename, d.doc_type, d.status, d.created_at,
                          substr(d.text, 1, 160) AS snippet
                   FROM documents d WHERE d.text LIKE ? ESCAPE '\\' OR d.filename LIKE ? ESCAPE '\\'
                   ORDER BY d.created_at DESC LIMIT ?""",
                (pattern, pattern, limit),
            ).fetchall()
    return [dict(r) for r in rows]


def analytics_overview() -> dict[str, Any]:
    with db.transaction() as conn:
        by_status = {r["status"]: r["n"] for r in conn.execute(
            "SELECT status, COUNT(*) AS n FROM documents GROUP BY status").fetchall()}
        totals = dict(conn.execute(
            "SELECT COUNT(*) AS documents, COALESCE(SUM(size_bytes), 0) AS total_bytes, "
            "COALESCE(SUM(word_count), 0) AS total_words, COALESCE(AVG(processing_ms), 0) AS avg_processing_ms "
            "FROM documents").fetchone())
        totals["avg_processing_ms"] = round(totals["avg_processing_ms"] or 0)
        document_types = [dict(r) for r in conn.execute(
            "SELECT COALESCE(doc_type, 'unclassified') AS doc_type, COUNT(*) AS count, "
            "ROUND(AVG(doc_type_confidence), 3) AS avg_confidence FROM documents "
            "WHERE status = 'completed' GROUP BY doc_type ORDER BY count DESC").fetchall()]
        file_types = [dict(r) for r in conn.execute(
            "SELECT file_type, COUNT(*) AS count FROM documents GROUP BY file_type ORDER BY count DESC").fetchall()]
        validation = [dict(r) for r in conn.execute(
            "SELECT COALESCE(validation_status, 'pending') AS status, COUNT(*) AS count "
            "FROM documents GROUP BY 1 ORDER BY count DESC").fetchall()]
        clauses = [dict(r) for r in conn.execute(
            "SELECT label, COUNT(DISTINCT document_id) AS documents, COUNT(*) AS occurrences, "
            "ROUND(AVG(confidence), 3) AS avg_confidence FROM extractions WHERE category = 'clause' "
            "GROUP BY label ORDER BY documents DESC, label LIMIT 12").fetchall()]
        entities = [dict(r) for r in conn.execute(
            "SELECT label, COUNT(*) AS count, ROUND(AVG(confidence), 3) AS avg_confidence FROM extractions "
            "WHERE category = 'entity' GROUP BY label ORDER BY count DESC").fetchall()]
        confidence_by_category = [dict(r) for r in conn.execute(
            "SELECT category, COUNT(*) AS count, ROUND(AVG(confidence), 3) AS avg_confidence "
            "FROM extractions GROUP BY category").fetchall()]
        daily = [dict(r) for r in conn.execute(
            "SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS count FROM documents "
            "WHERE created_at >= date('now', '-13 days') GROUP BY day ORDER BY day").fetchall()]
        failures = [dict(r) for r in conn.execute(
            "SELECT id, filename, error, updated_at FROM documents WHERE status = 'failed' "
            "ORDER BY updated_at DESC LIMIT 5").fetchall()]
    completed = by_status.get("completed", 0)
    failed = by_status.get("failed", 0)
    finished = completed + failed
    return {
        "totals": totals,
        "status": {
            "queued": by_status.get("queued", 0),
            "processing": by_status.get("processing", 0),
            "completed": completed,
            "failed": failed,
        },
        "success_rate": round(completed / finished, 3) if finished else None,
        "document_types": document_types,
        "file_types": file_types,
        "validation": validation,
        "top_clauses": clauses,
        "entities": entities,
        "confidence_by_category": confidence_by_category,
        "daily_uploads": daily,
        "recent_failures": failures,
    }
