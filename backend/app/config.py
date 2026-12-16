"""Runtime configuration. Every value can be overridden with an environment variable."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("DOCINTEL_DATA_DIR", PROJECT_ROOT / "data")).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "docintel.sqlite3"

MAX_UPLOAD_MB = float(os.environ.get("DOCINTEL_MAX_UPLOAD_MB", "25"))
MAX_UPLOAD_BYTES = int(MAX_UPLOAD_MB * 1024 * 1024)
MAX_FILES_PER_REQUEST = 20
ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt", ".csv")

WORKER_COUNT = max(1, int(os.environ.get("DOCINTEL_WORKERS", "2")))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DOCINTEL_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]
# "auto" uses Tesseract only when pytesseract and the Tesseract binary are installed; "off" disables OCR.
OCR_MODE = os.environ.get("DOCINTEL_OCR", "auto").lower()


def ensure_directories() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
