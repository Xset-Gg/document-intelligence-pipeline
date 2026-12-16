"""Weighted keyword classifier for contract types. Deterministic and explainable."""
from __future__ import annotations

import re
from dataclasses import dataclass

# key -> (human label, {keyword phrase: weight})
CONTRACT_KEYWORDS: dict[str, tuple[str, dict[str, int]]] = {
    "nda": (
        "Non-Disclosure Agreement",
        {
            "non-disclosure": 3, "nondisclosure": 3, "nda": 2,
            "confidential information": 2, "disclosing party": 3, "receiving party": 3,
            "confidentiality obligations": 2, "return or destroy": 1,
        },
    ),
    "msa": (
        "Master Services Agreement",
        {
            "master services agreement": 5, "msa": 2, "statement of work": 3,
            "service provider": 2, "service levels": 2, "deliverables": 1,
            "services": 1, "client": 1, "acceptance testing": 1,
        },
    ),
    "employment": (
        "Employment Agreement",
        {
            "employment agreement": 5, "employee": 2, "employer": 2, "salary": 2,
            "at-will": 2, "probationary period": 2, "position": 1, "benefits": 1,
            "termination of employment": 2,
        },
    ),
    "lease": (
        "Lease Agreement",
        {
            "lease agreement": 5, "landlord": 3, "tenant": 3, "premises": 2,
            "rent": 2, "security deposit": 2, "lease term": 2, "lessor": 2, "lessee": 2,
        },
    ),
    "software_license": (
        "Software License Agreement",
        {
            "license agreement": 4, "licensor": 3, "licensee": 3, "software": 2,
            "license grant": 3, "source code": 2, "end user": 1, "licensed product": 2,
        },
    ),
    "purchase": (
        "Purchase Agreement",
        {
            "purchase agreement": 5, "purchase price": 3, "seller": 2, "buyer": 2,
            "closing": 2, "purchase order": 2, "goods": 1, "title to the goods": 2,
        },
    ),
    "loan": (
        "Loan Agreement",
        {
            "loan agreement": 5, "lender": 3, "borrower": 3, "principal amount": 3,
            "interest rate": 2, "repayment": 2, "collateral": 2, "default interest": 2,
        },
    ),
}

_COMPILED: dict[str, list[tuple[re.Pattern[str], int]]] = {
    key: [(re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE), weight)
          for phrase, weight in keywords.items()]
    for key, (_, keywords) in CONTRACT_KEYWORDS.items()
}

MIN_SCORE = 4
MAX_OCCURRENCES_PER_KEYWORD = 5


@dataclass(frozen=True)
class ClassificationResult:
    key: str
    label: str
    confidence: float
    scores: dict[str, int]


def classify_document(text: str) -> ClassificationResult:
    scores: dict[str, int] = {}
    for key, patterns in _COMPILED.items():
        total = 0
        for pattern, weight in patterns:
            occurrences = min(len(pattern.findall(text)), MAX_OCCURRENCES_PER_KEYWORD)
            total += occurrences * weight
        scores[key] = total

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_key, best = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0
    named_scores = {CONTRACT_KEYWORDS[k][0]: v for k, v in scores.items() if v}

    if best < MIN_SCORE:
        return ClassificationResult("unclassified", "Unclassified", 0.0, named_scores)

    strength = min(1.0, best / 15)
    margin = (best - second) / best
    confidence = round(0.5 * strength + 0.5 * margin, 3)
    return ClassificationResult(best_key, CONTRACT_KEYWORDS[best_key][0], confidence, named_scores)
