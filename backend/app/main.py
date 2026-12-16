"""FastAPI application: upload, track, search and analyse documents."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import sqlite3
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi import Path as ApiPath
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from app import config, db, repository
from app.extractors import DocumentError, verify_signature
from app.worker import worker

logger = logging.getLogger("docintel")

DocId = Annotated[str, ApiPath(pattern=r"^[0-9a-f]{32}$", description="Document id")]
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
}


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    worker.start()
    worker.recover()
    logger.info("Document pipeline ready (FTS5 search: %s)", db.fts_enabled)
    yield
    worker.stop()


app = FastAPI(
    title="Enterprise Document Intelligence Pipeline",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Document not found")


async def _store_upload(upload: UploadFile, name: str) -> tuple[str, object]:
    """Validate one upload and persist it. Returns (outcome, payload)."""
    extension = Path(name).suffix.lower()
    if extension not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(config.ALLOWED_EXTENSIONS)
        return "rejected", f"Unsupported file type '{extension or 'none'}'. Allowed: {allowed}"

    data = await upload.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        return "rejected", f"File exceeds the {config.MAX_UPLOAD_MB:g} MB limit"
    if not data:
        return "rejected", "File is empty"
    try:
        verify_signature(extension, data)
    except DocumentError as exc:
        return "rejected", str(exc)

    digest = hashlib.sha256(data).hexdigest()
    existing = repository.get_document_by_hash(digest)
    if existing:
        return "duplicate", existing

    doc_id = uuid.uuid4().hex
    stored_name = f"{doc_id}{extension}"
    await asyncio.to_thread((config.UPLOAD_DIR / stored_name).write_bytes, data)
    now = db.now_iso()
    try:
        with db.transaction() as conn:
            conn.execute(
                """INSERT INTO documents (id, filename, file_type, size_bytes, sha256, stored_name,
                   status, stage, progress, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, 'queued', 'queued', 0, ?, ?)""",
                (doc_id, name, extension.lstrip("."), len(data), digest, stored_name, now, now),
            )
    except sqlite3.IntegrityError:
        # A concurrent identical upload won the race; clean up our copy and return the winner.
        (config.UPLOAD_DIR / stored_name).unlink(missing_ok=True)
        return "duplicate", repository.get_document_by_hash(digest)

    worker.enqueue(doc_id)
    return "accepted", repository.get_document(doc_id)


# ---------------------------------------------------------------- system
@app.get("/api/health", tags=["system"])
def health() -> dict:
    with db.transaction() as conn:
        conn.execute("SELECT 1").fetchone()
    return {
        "status": "ok",
        "queue_depth": worker.queue_depth(),
        "fts_enabled": db.fts_enabled,
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "allowed_extensions": list(config.ALLOWED_EXTENSIONS),
    }


# ---------------------------------------------------------------- documents
@app.post("/api/documents", status_code=202, tags=["documents"])
async def upload_documents(files: list[UploadFile] = File(...)) -> JSONResponse:
    if len(files) > config.MAX_FILES_PER_REQUEST:
        raise HTTPException(status_code=413, detail=f"At most {config.MAX_FILES_PER_REQUEST} files per request")
    accepted, duplicates, rejected = [], [], []
    for upload in files:
        name = Path(upload.filename or "").name[:255] or "untitled"
        outcome, payload = await _store_upload(upload, name)
        if outcome == "accepted":
            accepted.append(payload)
        elif outcome == "duplicate":
            duplicates.append(payload)
        else:
            rejected.append({"filename": name, "error": payload})
    body = {"accepted": accepted, "duplicates": duplicates, "rejected": rejected}
    status_code = 202 if (accepted or duplicates) else 422
    return JSONResponse(status_code=status_code, content=body)


@app.get("/api/documents", tags=["documents"])
def list_documents(
    status: Literal["queued", "processing", "completed", "failed"] | None = None,
    doc_type: str | None = Query(None, max_length=64),
    q: str | None = Query(None, max_length=200),
    sort: Literal["newest", "oldest", "name"] = "newest",
    limit: int = Query(25, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict:
    return repository.list_documents(status=status, doc_type=doc_type, query=q,
                                     sort=sort, limit=limit, offset=offset)


@app.get("/api/documents/{doc_id}", tags=["documents"])
def get_document(doc_id: DocId) -> dict:
    doc = repository.get_document(doc_id)
    if doc is None:
        raise _not_found()
    return doc


@app.get("/api/documents/{doc_id}/text", tags=["documents"])
def get_document_text(doc_id: DocId) -> dict:
    doc = repository.get_text(doc_id)
    if doc is None:
        raise _not_found()
    return {"id": doc["id"], "text": doc["text"] or "", "char_count": doc["char_count"]}


@app.get("/api/documents/{doc_id}/extractions", tags=["documents"])
def get_extractions(
    doc_id: DocId,
    category: Literal["field", "entity", "clause"] | None = None,
) -> dict:
    if repository.get_document(doc_id) is None:
        raise _not_found()
    return {"items": repository.list_extractions(doc_id, category)}


@app.get("/api/documents/{doc_id}/validation", tags=["documents"])
def get_validation(doc_id: DocId) -> dict:
    if repository.get_document(doc_id) is None:
        raise _not_found()
    return {"items": repository.list_validation(doc_id)}


@app.get("/api/documents/{doc_id}/logs", tags=["documents"])
def get_logs(doc_id: DocId, limit: int = Query(200, ge=1, le=1000)) -> dict:
    if repository.get_document(doc_id) is None:
        raise _not_found()
    return {"items": repository.list_logs(doc_id, limit)}


@app.get("/api/documents/{doc_id}/file", tags=["documents"])
def download_document(doc_id: DocId) -> FileResponse:
    doc = repository.get_document(doc_id)
    if doc is None:
        raise _not_found()
    path = config.UPLOAD_DIR / repository.get_stored_name(doc_id)
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Original file is no longer available")
    return FileResponse(
        path,
        media_type=MEDIA_TYPES.get(doc["file_type"], "application/octet-stream"),
        filename=doc["filename"],
    )


@app.post("/api/documents/{doc_id}/reprocess", status_code=202, tags=["documents"])
def reprocess_document(doc_id: DocId) -> dict:
    if repository.get_document(doc_id) is None:
        raise _not_found()
    repository.reset_for_reprocess(doc_id)
    worker.enqueue(doc_id)
    return repository.get_document(doc_id)


@app.delete("/api/documents/{doc_id}", status_code=204, tags=["documents"])
def delete_document(doc_id: DocId) -> Response:
    stored_name = repository.delete_document(doc_id)
    if stored_name is None:
        raise _not_found()
    (config.UPLOAD_DIR / stored_name).unlink(missing_ok=True)
    return Response(status_code=204)


# ---------------------------------------------------------------- search & analytics
@app.get("/api/search", tags=["search"])
def search_documents(
    q: str = Query(..., min_length=2, max_length=200),
    limit: int = Query(25, ge=1, le=100),
) -> dict:
    return {"query": q, "items": repository.search(q, limit)}


@app.get("/api/analytics/overview", tags=["analytics"])
def analytics_overview() -> dict:
    return {**repository.analytics_overview(), "queue_depth": worker.queue_depth()}
