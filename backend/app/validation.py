"""Document validation rules. Results are stored per document and summarised into one status."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.rules import parse_date

# Matches US SSN-shaped numbers. The value itself is never stored or logged, only the fact of a match.
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


@dataclass(frozen=True)
class RuleResult:
    rule: str
    severity: str  # info | warning | error
    passed: bool
    message: str


@dataclass
class ValidationInput:
    file_type: str
    text: str
    word_count: int
    doc_type: str
    doc_type_confidence: float
    fields: dict[str, str]
    extraction_warnings: list[str] = field(default_factory=list)
    csv_summary: dict | None = None


def validate(data: ValidationInput) -> list[RuleResult]:
    results: list[RuleResult] = []

    def add(rule: str, severity: str, passed: bool, message: str) -> None:
        results.append(RuleResult(rule, severity, passed, message))

    has_text = bool(data.text.strip())
    add("text_extracted", "error", has_text,
        "Text was extracted from the document." if has_text else "No text could be extracted.")
    add("minimum_content", "warning", data.word_count >= 20,
        f"Document contains {data.word_count} word(s).")

    if data.file_type == "csv":
        summary = data.csv_summary or {}
        ok = summary.get("column_count", 0) > 0 and summary.get("row_count", 0) > 0
        add("csv_structure", "error", ok,
            f"CSV has {summary.get('column_count', 0)} column(s) and {summary.get('row_count', 0)} row(s).")

    classified = data.doc_type != "unclassified"
    add("document_type_confidence", "warning", (not classified) or data.doc_type_confidence >= 0.5,
        f"Classification confidence is {data.doc_type_confidence:.2f}.")
    if classified:
        add("parties_identified", "warning", "parties" in data.fields,
            "Contracting parties were identified." if "parties" in data.fields
            else "No contracting parties were identified.")
        add("effective_date_present", "warning", "effective_date" in data.fields,
            "An effective date was found." if "effective_date" in data.fields
            else "No effective date was found.")
        add("governing_law_present", "warning", "governing_law" in data.fields,
            "A governing law clause was found." if "governing_law" in data.fields
            else "No governing law was found.")

    effective = parse_date(data.fields.get("effective_date", "")) if "effective_date" in data.fields else None
    expiration = parse_date(data.fields.get("expiration_date", "")) if "expiration_date" in data.fields else None
    if effective and expiration:
        in_order = expiration >= effective
        add("date_order", "error", in_order,
            "Expiration date is on or after the effective date." if in_order
            else "Expiration date falls before the effective date.")
    else:
        add("date_order", "error", True, "Date ordering check not applicable (dates not both present).")

    ssn_found = bool(SSN_RE.search(data.text))
    add("sensitive_identifier_pattern", "warning", not ssn_found,
        "Possible Social Security number pattern found; review before sharing." if ssn_found
        else "No sensitive identifier patterns detected.")

    if data.extraction_warnings:
        for warning in data.extraction_warnings:
            add("extraction_quality", "warning", False, warning)
    else:
        add("extraction_quality", "info", True, "No extraction issues were reported.")
    return results


def summarize(results: list[RuleResult]) -> str:
    if any(not r.passed and r.severity == "error" for r in results):
        return "failed"
    if any(not r.passed and r.severity == "warning" for r in results):
        return "warnings"
    return "passed"
