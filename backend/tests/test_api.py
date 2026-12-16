"""Integration tests for the HTTP API, exercising real uploads and background processing."""
from __future__ import annotations

import io

import docx
import pymupdf
from fastapi.testclient import TestClient

from conftest import upload, wait_for_document

NDA_BYTES = (
    b"MUTUAL NON-DISCLOSURE AGREEMENT\n"
    b"This Mutual Non-Disclosure Agreement is entered into as of March 3, 2025 (the \"Effective Date\") "
    b"by and between Acme Corp (\"Acme\") and Globex Holdings Inc. (\"Globex\").\n"
    b"1. Confidential Information. The receiving party shall keep all confidential information confidential.\n"
    b"2. Term. This Agreement shall remain in effect for a term of two (2) years from the Effective Date.\n"
    b"3. Governing Law. This Agreement shall be governed by the laws of the State of Delaware.\n"
    b"4. Non-Compete. During the term neither party shall engage in a competing business.\n"
)


def _docx_bytes() -> bytes:
    document = docx.Document()
    document.add_paragraph("LEASE AGREEMENT")
    document.add_paragraph("Landlord and tenant agree to the premises lease terms. Rent is due monthly.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Tenant"
    table.rows[0].cells[1].text = "Harbor Cafe Inc"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _pdf_bytes() -> bytes:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 90), "SOFTWARE LICENSE AGREEMENT", fontsize=12)
    page.insert_text((72, 120), "This Agreement is governed by the laws of the State of New York.", fontsize=10)
    page.insert_text((72, 140), "Licensor hereby grants a non-exclusive license to the Licensed Product.", fontsize=10)
    data = pdf.tobytes()
    pdf.close()
    return data


def test_health_reports_ok(client: TestClient):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert ".pdf" in body["allowed_extensions"]


def test_text_contract_is_processed_end_to_end(client: TestClient):
    response = upload(client, "nda_acme.txt", NDA_BYTES, "text/plain")
    assert response.status_code == 202
    created = response.json()["accepted"][0]
    doc = wait_for_document(client, created["id"])

    assert doc["status"] == "completed"
    assert doc["doc_type"] == "nda"
    assert doc["validation_status"] in ("passed", "warnings")
    assert doc["word_count"] > 20

    fields = client.get(f"/api/documents/{doc['id']}/extractions", params={"category": "field"}).json()["items"]
    labels = {item["label"]: item for item in fields}
    assert labels["parties"]["value"].startswith("Acme Corp")
    assert labels["governing_law"]["value"] == "State of Delaware"

    clauses = client.get(f"/api/documents/{doc['id']}/extractions", params={"category": "clause"}).json()["items"]
    assert any(c["label"] == "non_compete" for c in clauses)
    assert all(0 < c["confidence"] <= 1 for c in clauses)

    logs = client.get(f"/api/documents/{doc['id']}/logs").json()["items"]
    assert any("Classified as" in log["message"] for log in logs)
    assert any(log["message"].startswith("Processing completed") for log in logs)


def test_docx_tables_are_extracted(client: TestClient):
    doc_id = upload(client, "lease.docx", _docx_bytes()).json()["accepted"][0]["id"]
    doc = wait_for_document(client, doc_id)
    assert doc["status"] == "completed"
    text = client.get(f"/api/documents/{doc_id}/text").json()["text"]
    assert "Harbor Cafe Inc" in text
    assert doc["doc_type"] == "lease" or doc["doc_type"] == "unclassified"


def test_pdf_text_is_extracted_and_license_classified(client: TestClient):
    doc_id = upload(client, "license.pdf", _pdf_bytes()).json()["accepted"][0]["id"]
    doc = wait_for_document(client, doc_id)
    assert doc["status"] == "completed"
    assert doc["page_count"] == 1
    assert doc["doc_type"] == "software_license"
    text = client.get(f"/api/documents/{doc_id}/text").json()["text"]
    assert "Licensed Product" in text


def test_csv_is_profiled(client: TestClient):
    csv_bytes = b"vendor,value\nAcme Corp,100\nGlobex Inc,250\n"
    doc_id = upload(client, "register.csv", csv_bytes).json()["accepted"][0]["id"]
    doc = wait_for_document(client, doc_id)
    assert doc["status"] == "completed"
    assert doc["word_count"] > 0
    text = client.get(f"/api/documents/{doc_id}/text").json()["text"]
    assert "Columns: vendor, value" in text
    assert "Rows: 2" in text


def test_csv_register_with_weak_contract_signal_is_unclassified(client: TestClient):
    # One passing mention of a contract term in a register is not enough evidence for a contract type.
    csv_bytes = (b"vendor,contract_type,owner\n"
                 b"Acme,Lease Agreement,ops@example.com\n"
                 b"Globex,Software Support,legal@example.com\n")
    doc_id = upload(client, "register-weak.csv", csv_bytes).json()["accepted"][0]["id"]
    doc = wait_for_document(client, doc_id)
    assert doc["status"] == "completed"
    assert doc["doc_type"] == "unclassified"


def test_unsupported_extension_is_rejected(client: TestClient):
    response = upload(client, "malware.exe", b"MZ\x90\x00")
    assert response.status_code == 422
    assert "Unsupported file type" in response.json()["rejected"][0]["error"]


def test_renamed_binary_is_rejected_by_signature(client: TestClient):
    response = upload(client, "fake.pdf", b"this is not really a pdf")
    assert response.status_code == 422
    assert "not a valid PDF" in response.json()["rejected"][0]["error"]


def test_empty_file_is_rejected(client: TestClient):
    response = upload(client, "empty.txt", b"")
    assert response.status_code == 422
    assert response.json()["rejected"][0]["error"] == "File is empty"


def test_duplicate_upload_returns_existing_document(client: TestClient):
    unique = NDA_BYTES + b"Unique marker for duplicate test 7731.\n"
    first = upload(client, "dup-a.txt", unique).json()["accepted"][0]
    wait_for_document(client, first["id"])
    second = upload(client, "dup-b.txt", unique).json()
    assert second["accepted"] == []
    assert second["duplicates"][0]["id"] == first["id"]


def test_search_finds_document_by_body_term(client: TestClient):
    marker = b"Quetzal Harbour Partnership clause for search verification.\n" + NDA_BYTES
    doc_id = upload(client, "search-target.txt", marker).json()["accepted"][0]["id"]
    wait_for_document(client, doc_id)
    results = client.get("/api/search", params={"q": "Quetzal Harbour"}).json()["items"]
    assert any(item["document_id"] == doc_id for item in results)


def test_search_requires_minimum_length(client: TestClient):
    assert client.get("/api/search", params={"q": "a"}).status_code == 422


def test_list_filters_and_pagination(client: TestClient):
    response = client.get("/api/documents", params={"status": "completed", "limit": 2, "offset": 0})
    body = response.json()
    assert response.status_code == 200
    assert body["limit"] == 2
    assert body["total"] >= len(body["items"])
    assert all(item["status"] == "completed" for item in body["items"])


def test_invalid_document_id_is_a_validation_error(client: TestClient):
    assert client.get("/api/documents/not-a-real-id").status_code == 422


def test_unknown_document_is_404(client: TestClient):
    assert client.get("/api/documents/" + "0" * 32).status_code == 404


def test_analytics_reflects_database_contents(client: TestClient):
    body = client.get("/api/analytics/overview").json()
    assert body["totals"]["documents"] >= 1
    assert body["status"]["completed"] >= 1
    assert any(item["doc_type"] == "nda" for item in body["document_types"])
    assert body["daily_uploads"]


def test_reprocess_and_delete_lifecycle(client: TestClient):
    doc_id = upload(client, "lifecycle.txt", NDA_BYTES + b"lifecycle marker 9911\n").json()["accepted"][0]["id"]
    wait_for_document(client, doc_id)

    reprocessed = client.post(f"/api/documents/{doc_id}/reprocess")
    assert reprocessed.status_code == 202
    assert wait_for_document(client, doc_id)["status"] == "completed"

    download = client.get(f"/api/documents/{doc_id}/file")
    assert download.status_code == 200
    assert download.content.startswith(b"MUTUAL NON-DISCLOSURE")

    assert client.delete(f"/api/documents/{doc_id}").status_code == 204
    assert client.get(f"/api/documents/{doc_id}").status_code == 404
    assert client.delete(f"/api/documents/{doc_id}").status_code == 404
