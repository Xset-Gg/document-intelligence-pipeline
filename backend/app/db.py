"""SQLite persistence layer: schema, connections and the FTS5 search index."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id                  TEXT PRIMARY KEY,
    filename            TEXT NOT NULL,
    file_type           TEXT NOT NULL,
    size_bytes          INTEGER NOT NULL,
    sha256              TEXT NOT NULL UNIQUE,
    stored_name         TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued', 'processing', 'completed', 'failed')),
    stage               TEXT,
    progress            REAL NOT NULL DEFAULT 0,
    error               TEXT,
    doc_type            TEXT,
    doc_type_confidence REAL,
    page_count          INTEGER,
    word_count          INTEGER,
    char_count          INTEGER,
    text                TEXT,
    validation_status   TEXT,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    processed_at        TEXT,
    processing_ms       INTEGER
);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_documents_created ON documents(created_at);
CREATE INDEX IF NOT EXISTS idx_documents_type ON documents(doc_type);

CREATE TABLE IF NOT EXISTS extractions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    category    TEXT NOT NULL CHECK (category IN ('field', 'entity', 'clause')),
    label       TEXT NOT NULL,
    value       TEXT NOT NULL,
    confidence  REAL NOT NULL,
    snippet     TEXT,
    char_start  INTEGER,
    char_end    INTEGER
);
CREATE INDEX IF NOT EXISTS idx_extractions_doc ON extractions(document_id, category);
CREATE INDEX IF NOT EXISTS idx_extractions_label ON extractions(label);

CREATE TABLE IF NOT EXISTS validation_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    rule        TEXT NOT NULL,
    severity    TEXT NOT NULL CHECK (severity IN ('info', 'warning', 'error')),
    passed      INTEGER NOT NULL,
    message     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_validation_doc ON validation_results(document_id);

CREATE TABLE IF NOT EXISTS processing_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL,
    level       TEXT NOT NULL,
    stage       TEXT,
    message     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_logs_doc ON processing_logs(document_id, id);
"""

FTS_SCHEMA = (
    "CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5("
    "document_id UNINDEXED, filename, body, tokenize = 'unicode61')"
)

# Set during init_db(). When FTS5 is unavailable, search falls back to LIKE queries.
fts_enabled = False


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, roll back on any exception."""
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    global fts_enabled
    config.ensure_directories()
    with transaction() as conn:
        conn.executescript(SCHEMA)
        try:
            conn.execute(FTS_SCHEMA)
            fts_enabled = True
        except sqlite3.OperationalError:
            fts_enabled = False
