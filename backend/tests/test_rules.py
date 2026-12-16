"""Unit tests for the deterministic analysis rules (no database, no HTTP)."""
from __future__ import annotations

from datetime import date

from app.classifier import classify_document
from app.rules import extract_clauses, extract_entities, extract_fields, parse_date
from app.validation import ValidationInput, summarize, validate

NDA = (
    "MUTUAL NON-DISCLOSURE AGREEMENT\n"
    "This Mutual Non-Disclosure Agreement is entered into as of March 3, 2025 (the \"Effective Date\") "
    "by and between Acme Corp (\"Acme\") and Globex Holdings Inc. (\"Globex\").\n"
    "1. Confidential Information. The receiving party shall keep all confidential information strictly confidential.\n"
    "2. Term. This Agreement shall remain in effect for a term of two (2) years from the Effective Date.\n"
    "3. Governing Law. This Agreement shall be governed by the laws of the State of Delaware, without regard to conflicts.\n"
    "Contact jordan@acme.example. Fee of USD 48,000.00 and 12% interest apply.\n"
)


def test_parse_date_supports_common_formats():
    assert parse_date("2025-03-03") == date(2025, 3, 3)
    assert parse_date("March 3, 2025") == date(2025, 3, 3)
    assert parse_date("3 March 2025") == date(2025, 3, 3)
    assert parse_date("3/3/2025") == date(2025, 3, 3)
    assert parse_date("not a date") is None


def test_classifier_identifies_nda():
    result = classify_document(NDA)
    assert result.key == "nda"
    assert result.confidence > 0.5


def test_classifier_returns_unclassified_for_unrelated_text():
    result = classify_document("The quick brown fox jumps over the lazy dog. Nothing legal here at all.")
    assert result.key == "unclassified"
    assert result.confidence == 0.0


def test_field_extraction_finds_parties_dates_and_governing_law():
    fields = {f.label: f for f in extract_fields(NDA)}
    assert fields["parties"].value == "Acme Corp and Globex Holdings Inc"
    assert fields["parties"].confidence >= 0.9  # quoted defined terms raise confidence
    assert fields["effective_date"].value == "March 3, 2025"
    assert fields["governing_law"].value == "State of Delaware"
    assert fields["term"].value == "two (2) years"
    assert fields["document_title"].value == "MUTUAL NON-DISCLOSURE AGREEMENT"


def test_entity_extraction_normalises_dates_and_money():
    entities = extract_entities(NDA)
    by_label: dict[str, list[str]] = {}
    for entity in entities:
        by_label.setdefault(entity.label, []).append(entity.value)
    assert "2025-03-03" in by_label["date"]
    assert "USD 48,000.00" in by_label["money"]
    assert "jordan@acme.example" in by_label["email"]
    assert "12%" in by_label["percentage"]
    assert any("Acme" in org for org in by_label["organization"])


def test_clause_extraction_reports_confidence_within_bounds():
    clauses = extract_clauses(NDA)
    labels = {c.label for c in clauses}
    assert "confidentiality" in labels
    assert "non_solicitation" not in labels
    assert all(0.0 < c.confidence <= 0.95 for c in clauses)


def test_validation_flags_expiration_before_effective_date():
    results = validate(ValidationInput(
        file_type="txt", text="x " * 30, word_count=30, doc_type="nda", doc_type_confidence=0.9,
        fields={"parties": "A and B", "effective_date": "March 3, 2025",
                "expiration_date": "January 1, 2024", "governing_law": "Delaware"},
    ))
    assert summarize(results) == "failed"
    assert any(r.rule == "date_order" and not r.passed for r in results)


def test_validation_warns_on_sensitive_number_without_storing_it():
    text = "Employee SSN 123-45-6789 appears in this agreement text. " * 3
    results = validate(ValidationInput(
        file_type="txt", text=text, word_count=len(text.split()), doc_type="unclassified",
        doc_type_confidence=0.0, fields={},
    ))
    flagged = [r for r in results if r.rule == "sensitive_identifier_pattern"]
    assert flagged and not flagged[0].passed
    assert "123-45-6789" not in flagged[0].message
