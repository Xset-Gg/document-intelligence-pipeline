"""CUAD-inspired field, entity and clause extraction using explicit, auditable rules.

Every finding carries a confidence score that reflects how specific the rule matched.
No model downloads, GPUs or external APIs are involved.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime

MAX_ENTITIES_PER_LABEL = 100
MAX_CLAUSE_HITS = 3

# ---------------------------------------------------------------- dates
MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE_PATTERN = (
    r"(?:\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}/\d{1,2}/\d{4}"
    rf"|{MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTHS}\s+\d{{4}})"
)
DATE_RE = re.compile(DATE_PATTERN, re.IGNORECASE)


def parse_date(value: str) -> date | None:
    cleaned = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", value.strip()).replace(",", "")
    cleaned = " ".join(cleaned.split())
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%B %d %Y", "%d %B %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------- field rules (CUAD-style)
PARTY_RE = re.compile(
    r"\b[Bb]etween\s+(?P<a>[A-Z][^;\n]{2,200}?)\s+and\s+(?P<b>[A-Z][^;\n]{2,200}?)(?=\s*\(|\s*[,;.\n]|$)",
    re.MULTILINE,
)
EFFECTIVE_DATE_RE = re.compile(
    rf"\beffective\s+(?:as\s+of\s+|date\s*[:\-]?\s*)?(?P<value>{DATE_PATTERN})", re.IGNORECASE
)
# "as of March 3, 2025 (the "Effective Date")" - the defined term follows the date.
EFFECTIVE_DEFINED_RE = re.compile(
    rf"(?P<value>{DATE_PATTERN})\s*\(\s*(?:the\s+)?[\"“]?effective\s+date",
    re.IGNORECASE,
)
AGREEMENT_DATE_RE = re.compile(
    rf"\b(?:dated|made\s+(?:and\s+entered\s+into\s+)?(?:as\s+of|on)|entered\s+into\s+(?:as\s+of|on))\s+(?P<value>{DATE_PATTERN})",
    re.IGNORECASE,
)
EXPIRATION_RE = re.compile(
    rf"\b(?:expir(?:es|ation|ing|y)(?:\s+date)?|terminat(?:es|ion)\s+date|ends?\s+on|until)\s*"
    rf"(?:(?:on|is|shall\s+be)\s+)?(?P<value>{DATE_PATTERN})",
    re.IGNORECASE,
)
TERM_RE = re.compile(
    r"\b(?:initial\s+)?term\s+of\s+(?P<value>(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|"
    r"twenty-four|thirty-six)\s*(?:\(\d+\)\s*)?(?:years?|months?|days?))",
    re.IGNORECASE,
)
GOVERNING_LAW_RE = re.compile(
    r"\bgoverned\s+by\b[^.;\n]{0,60}?\blaws?\s+of\s+(?:the\s+)?(?P<value>[A-Za-z][A-Za-z ]{2,60}?)"
    r"(?=[.,;\n]|\s+without\b|\s+and\s+(?:the\s+)?(?:venue|jurisdiction))",
    re.IGNORECASE,
)
NOTICE_RE = re.compile(
    r"\b(?P<value>\d+\s*(?:\(\d+\)\s*)?(?:calendar\s+|business\s+)?(?:days?|months?|weeks?)"
    r"['’]?\s+(?:prior\s+)?(?:written\s+)?notice)",
    re.IGNORECASE,
)
TITLE_HINT_RE = re.compile(
    r"\b(agreement|contract|nda|lease|license|licence|order|policy|statement of work|addendum|amendment)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------- entity rules
MONEY_RE = re.compile(
    r"(?:(?:USD|US\$|EUR|GBP|\$|€|£)\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?(?:\s?(?:million|billion|thousand))?"
    r"|\b\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?\s?(?:USD|EUR|GBP|dollars|euros|pounds))",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PERCENT_RE = re.compile(r"\b\d{1,3}(?:\.\d+)?\s?%")
ORG_RE = re.compile(
    r"\b((?:[A-Z][\w&'.-]*\s){1,4}(?:Inc\.?|LLC|L\.L\.C\.|Ltd\.?|Corp\.?|Corporation|GmbH|LLP|PLC|Company|Co\.|Holdings|Group))"
)
SIGNATORY_RE = re.compile(
    r"(?im)^\s*(?:By|Name|Signed by|Signatory)\s*:\s*(?P<value>[A-Z][a-zA-Z'.-]+(?:\s+[A-Z][a-zA-Z'.-]+){1,2})\s*$"
)

# ---------------------------------------------------------------- clause rules (CUAD-inspired categories)
CLAUSE_DEFINITIONS: dict[str, tuple[str, list[str]]] = {
    "confidentiality": ("Confidentiality", [
        r"confidential(?:ity)?\s+(?:information|obligations?|agreement|terms)",
        r"\bnon-?disclosure\s+(?:obligations?|provisions?|terms|covenants?)\b",
        r"\bshall\s+(?:not|keep)\s+.{0,40}\bconfidential",
    ]),
    "non_compete": ("Non-Compete", [
        r"\bnon-?compet(?:e|ition)\b",
        r"\bshall\s+not\s+(?:directly\s+or\s+indirectly\s+)?(?:engage|compete)\b",
    ]),
    "non_solicitation": ("Non-Solicitation", [
        r"\bnon-?solicit",
        r"\bshall\s+not\s+solicit\b",
    ]),
    "exclusivity": ("Exclusivity", [
        r"\bexclusive\s+(?:right|license|licensee|dealer|distributor|provider|supplier)",
        r"\bexclusivity\b",
    ]),
    "termination_for_convenience": ("Termination for Convenience", [
        r"terminate\s+.{0,60}?\bfor\s+convenience\b",
        r"terminate\s+.{0,40}\bat\s+any\s+time\b",
        r"\bwithout\s+cause\b.{0,60}\bterminat",
    ]),
    "anti_assignment": ("Anti-Assignment", [
        r"\b(?:may\s+not|shall\s+not|cannot|not\s+be\s+entitled\s+to)\s+(?:assign|transfer)\b",
        r"\bassignment\s+.{0,40}\bwithout\s+.{0,20}consent\b",
    ]),
    "change_of_control": ("Change of Control", [
        r"change\s+(?:of|in)\s+control",
    ]),
    "cap_on_liability": ("Cap on Liability", [
        r"\blimitation\s+of\s+liability\b",
        r"\b(?:aggregate|total|maximum)\s+liabilit",
        r"\bliability\s+(?:shall\s+)?(?:not|will\s+not)\s+exceed\b",
    ]),
    "indemnification": ("Indemnification", [
        r"\bindemnif(?:y|ies|ication|ied|ier)\b",
        r"\bhold\s+harmless\b",
    ]),
    "insurance": ("Insurance", [
        r"\binsurance\b.{0,120}\b(?:coverage|policy|policies|maintain)\b",
        r"\bmaintain\s+.{0,60}\binsurance\b",
    ]),
    "ip_ownership": ("IP Ownership", [
        r"intellectual\s+property\s+(?:rights\s+)?(?:shall\s+)?(?:belong|vest|be\s+owned)",
        r"\bwork\s+made\s+for\s+hire\b",
        r"\bhereby\s+assigns?\b",
    ]),
    "license_grant": ("License Grant", [
        r"\bhereby\s+grants?\b.{0,80}\blicen[cs]e\b",
        r"\b(?:non-?exclusive|royalty-?free|perpetual|irrevocable)\s+licen[cs]e\b",
    ]),
    "audit_rights": ("Audit Rights", [
        r"\baudit(?:s|ed|ing)?\b.{0,80}\b(?:books|records|accounts|right)\b",
    ]),
    "most_favored_nation": ("Most Favored Nation", [
        r"most[-\s]favou?red",
    ]),
    "warranty": ("Warranty", [
        r"\bwarrant(?:s|y|ies)\b.{0,80}\b(?:period|duration|months|years)\b",
        r"\bdisclaims?\s+all\s+warranties\b",
    ]),
    "renewal": ("Renewal", [
        r"\bautomatic(?:ally)?\s+renew",
        r"\brenew(?:s|al|ed)?\b.{0,60}\b(?:term|period)\b",
    ]),
    "liquidated_damages": ("Liquidated Damages", [
        r"\bliquidated\s+damages\b",
    ]),
    "force_majeure": ("Force Majeure", [
        r"\bforce\s+majeure\b",
    ]),
    "dispute_resolution": ("Dispute Resolution", [
        r"\barbitration\b",
        r"\bexclusive\s+jurisdiction\b",
        r"\bsubmit\s+to\s+the\s+jurisdiction\b",
    ]),
    "non_disparagement": ("Non-Disparagement", [
        r"\bnon-?disparag",
    ]),
    "minimum_commitment": ("Minimum Commitment", [
        r"\bminimum\s+(?:purchase|commitment|order|volume|annual)",
    ]),
}

_CLAUSE_COMPILED = {
    key: (label, [re.compile(p, re.IGNORECASE) for p in patterns])
    for key, (label, patterns) in CLAUSE_DEFINITIONS.items()
}
SEGMENT_RE = re.compile(r"[^\n.!?;]+[.!?;]*")


@dataclass
class Finding:
    category: str  # field | entity | clause
    label: str
    value: str
    confidence: float
    snippet: str = ""
    char_start: int | None = None
    char_end: int | None = None


def snippet_around(text: str, start: int, end: int, radius: int = 120) -> str:
    chunk = text[max(0, start - radius): min(len(text), end + radius)]
    return " ".join(chunk.split())


def _clean(value: str) -> str:
    return " ".join(value.split()).strip(" ,;:\"'“”")


def extract_fields(text: str) -> list[Finding]:
    findings: list[Finding] = []

    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if 3 <= len(first_line) <= 120 and TITLE_HINT_RE.search(first_line):
        start = text.find(first_line)
        findings.append(Finding("field", "document_title", first_line, 0.7, first_line, start,
                                start + len(first_line)))

    match = PARTY_RE.search(text)
    if match:
        # Drop trailing descriptions such as ", a Delaware corporation" or "(the "Client")".
        first = _clean(re.split(r"\s*[,(]", match.group("a"))[0]).rstrip(".")
        second = _clean(re.split(r"\s*[,(]", match.group("b"))[0]).rstrip(".")
        if first and second and first.lower() != second.lower():
            quoted = bool(re.search(r"\(\s*[\"“]", match.group(0)))
            findings.append(Finding(
                "field", "parties", f"{first} and {second}", 0.9 if quoted else 0.75,
                snippet_around(text, match.start(), match.end()), match.start(), match.end(),
            ))

    # label -> (candidate regexes in preference order, confidence)
    single_specs: list[tuple[str, list[re.Pattern[str]], float]] = [
        ("effective_date", [EFFECTIVE_DATE_RE, EFFECTIVE_DEFINED_RE], 0.9),
        ("agreement_date", [AGREEMENT_DATE_RE], 0.75),
        ("expiration_date", [EXPIRATION_RE], 0.85),
        ("term", [TERM_RE], 0.8),
        ("governing_law", [GOVERNING_LAW_RE], 0.85),
        ("notice_period", [NOTICE_RE], 0.75),
    ]
    for label, regexes, confidence in single_specs:
        for regex in regexes:
            match = regex.search(text)
            if match:
                value = _clean(match.group("value"))
                findings.append(Finding(
                    "field", label, value, confidence,
                    snippet_around(text, match.start(), match.end()),
                    match.start("value"), match.end("value"),
                ))
                break
    return findings


def extract_entities(text: str) -> list[Finding]:
    results: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    counts: Counter[str] = Counter()

    def add(label: str, value: str, confidence: float, start: int, end: int) -> None:
        key = (label, value.lower())
        if not value or key in seen or counts[label] >= MAX_ENTITIES_PER_LABEL:
            return
        seen.add(key)
        counts[label] += 1
        results.append(Finding("entity", label, value, confidence,
                               snippet_around(text, start, end, 60), start, end))

    for match in DATE_RE.finditer(text):
        parsed = parse_date(match.group(0))
        if parsed:
            confidence = 0.8 if "/" in match.group(0) else 0.95
            add("date", parsed.isoformat(), confidence, match.start(), match.end())
    for match in MONEY_RE.finditer(text):
        add("money", _clean(match.group(0)), 0.9, match.start(), match.end())
    for match in EMAIL_RE.finditer(text):
        add("email", match.group(0), 0.97, match.start(), match.end())
    for match in PERCENT_RE.finditer(text):
        add("percentage", match.group(0).replace(" ", ""), 0.95, match.start(), match.end())
    for match in ORG_RE.finditer(text):
        name = re.sub(r"^(?:The|the)\s+", "", _clean(match.group(1)))
        add("organization", name, 0.8, match.start(), match.end())
    for match in SIGNATORY_RE.finditer(text):
        add("signatory", _clean(match.group("value")), 0.7, match.start(), match.end())
    return results


def _clause_segments(text: str) -> list[tuple[int, int, str]]:
    """Sentence-like segments. A short heading such as "4. Non-Compete." is joined with the next segment."""
    raw = [(m.start(), m.end(), m.group(0).strip()) for m in SEGMENT_RE.finditer(text)]
    raw = [seg for seg in raw if len(seg[2]) >= 3]
    segments: list[tuple[int, int, str]] = []
    for index, (start, end, sentence) in enumerate(raw):
        if len(sentence) < 25 and index + 1 < len(raw):
            next_start, next_end, next_sentence = raw[index + 1]
            segments.append((start, next_end, f"{sentence} {next_sentence}"))
        elif len(sentence) >= 8:
            segments.append((start, end, sentence))
    return segments


def extract_clauses(text: str) -> list[Finding]:
    segments = _clause_segments(text)
    findings: list[Finding] = []
    for key, (_label, patterns) in _CLAUSE_COMPILED.items():
        hits: list[tuple[float, int, int, str]] = []
        for start, end, sentence in segments:
            matched = sum(1 for pattern in patterns if pattern.search(sentence))
            if not matched:
                continue
            confidence = 0.7 + 0.1 * (matched - 1)
            if 40 <= len(sentence) <= 400:
                confidence += 0.05
            hits.append((min(confidence, 0.95), start, end, sentence))
        hits.sort(key=lambda hit: hit[0], reverse=True)
        for confidence, start, end, sentence in hits[:MAX_CLAUSE_HITS]:
            excerpt = sentence[:500]
            findings.append(Finding("clause", key, excerpt, round(confidence, 3), excerpt, start, end))
    return findings
