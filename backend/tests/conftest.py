"""Test configuration: isolate every test run in a temporary data directory."""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# Must be set before the application modules are imported.
os.environ["DOCINTEL_DATA_DIR"] = tempfile.mkdtemp(prefix="docintel-tests-")
os.environ["DOCINTEL_OCR"] = "off"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def wait_for_document(client: TestClient, doc_id: str, timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        doc = client.get(f"/api/documents/{doc_id}").json()
        if doc["status"] in ("completed", "failed"):
            return doc
        time.sleep(0.1)
    raise AssertionError(f"Document {doc_id} did not finish within {timeout}s")


def upload(client: TestClient, filename: str, content: bytes, mime: str = "application/octet-stream"):
    return client.post("/api/documents", files={"files": (filename, content, mime)})
