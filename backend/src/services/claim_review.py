"""Automated claim review.

Reads the evidence, runs a fixed set of checks and explains every point of the score.
It only advises: nothing here can approve or reject a claim. Gemini, when configured,
can read photos and add concerns, but it can never lower the score.
"""

import io
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pypdf import PdfReader

from src.services import ai
from src.services.pricing import money

logger = logging.getLogger("ensurevault")

# The kinds of evidence we'd expect to see for each type of insurance.
EXPECTED_DOCUMENTS = {
    "Health": {"Medical Bill", "Medical Report"},
    "Car": {"Police Report", "Repair Estimate"},
    "Home": {"Police Report", "Repair Estimate"},
}
MAX_PDF_PAGES = 20
MAX_TEXT = 100_000


@dataclass
class Document:
    doc_type: str
    name: str
    mime_type: str
    content: bytes
    reused_in_claims: list[int] = field(default_factory=list)


@dataclass
class Reading:
    """What was found in one document, by text extraction or by Gemini."""

    name: str
    doc_type: str
    read_by: str  # "text", "gemini" or "nobody"
    people: list[str] = field(default_factory=list)
    amounts: list[float] = field(default_factory=list)
    dates: list[str] = field(default_factory=list)
    concerns: list[str] = field(default_factory=list)
    names_customer: bool = False


@dataclass
class Signal:
    code: str
    label: str
    detail: str
    points: int


@dataclass
class Facts:
    customer_name: str
    policy_type: str
    claim_amount: Decimal
    coverage_left: Decimal
    incident_date: date
    filed_on: date
    days_into_policy: int
    other_claims_last_year: int
    same_incident_claims: int
    premium_overdue: bool
    description: str


@dataclass
class Review:
    score: int
    level: str
    summary: str
    signals: list[Signal]
    readings: list[Reading]
    ai_status: str

    def signals_json(self) -> list[dict[str, Any]]:
        return [asdict(s) for s in self.signals]

    def readings_json(self) -> list[dict[str, Any]]:
        return [asdict(r) for r in self.readings]


_AMOUNT = re.compile(
    r"(?:₹|\brs\.?|\binr)\s*([\d,]+(?:\.\d{1,2})?)"
    r"|\b(?:total|amount)\b[^\d\n]{0,25}([\d,]+(?:\.\d{1,2})?)",
    re.I,
)
_DATES = [
    (re.compile(r"\b\d{4}-\d{2}-\d{2}\b"), ["%Y-%m-%d"]),
    (re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"), ["%d/%m/%Y"]),
    (re.compile(r"\b\d{1,2}-\d{1,2}-\d{4}\b"), ["%d-%m-%Y"]),
    (re.compile(r"\b\d{1,2} [A-Za-z]{3,9} \d{4}\b"), ["%d %b %Y", "%d %B %Y"]),
]


def extract_text(document: Document) -> str:
    if document.mime_type != "application/pdf":
        return ""
    try:
        reader = PdfReader(io.BytesIO(document.content))
        text = ""
        for page in reader.pages[:MAX_PDF_PAGES]:
            text += (page.extract_text() or "") + "\n"
            if len(text) > MAX_TEXT:
                break
        return text[:MAX_TEXT]
    except Exception as e:  # a damaged or hostile PDF must not stop the review
        logger.warning("Could not read a PDF: %s", type(e).__name__)
        return ""


def find_amounts(text: str) -> list[float]:
    found = []
    for match in _AMOUNT.finditer(text):
        digits = (match.group(1) or match.group(2)).replace(",", "")
        if digits and float(digits) > 0:
            found.append(float(digits))
    return sorted(set(found))


def find_dates(text: str) -> list[date]:
    found = set()
    for pattern, formats in _DATES:
        for raw in pattern.findall(text):
            for fmt in formats:
                try:
                    found.add(datetime.strptime(raw, fmt).date())
                    break
                except ValueError:
                    continue
    return sorted(found)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", text.lower()))


def mentions(name: str, text: str) -> bool:
    """True when every part of the name appears, in any order."""
    parts = _words(name)
    return bool(parts) and parts <= _words(text)


def read_document(document: Document, customer_name: str) -> Reading:
    text = extract_text(document)
    if not text.strip():
        return Reading(document.name, document.doc_type, "nobody")
    return Reading(
        name=document.name,
        doc_type=document.doc_type,
        read_by="text",
        amounts=find_amounts(text),
        dates=[d.isoformat() for d in find_dates(text)],
        names_customer=mentions(customer_name, text),
    )


def _add_ai_readings(readings: list[Reading], result: ai.AiReview, customer_name: str) -> None:
    for item in result.documents:
        if not 1 <= item.document_number <= len(readings):
            continue
        reading = readings[item.document_number - 1]
        reading.concerns = [c[:300] for c in item.concerns[:5]]
        reading.people = item.people[:10]
        # Text taken straight from a PDF is exact, so the model only fills in the gaps.
        if reading.read_by == "nobody" and item.readable:
            reading.read_by = "gemini"
            reading.amounts = sorted({a for a in item.amounts if a > 0})
            reading.dates = sorted({d.isoformat() for d in item.dates})
            reading.names_customer = any(mentions(customer_name, p) for p in item.people)


def find_signals(facts: Facts, documents: list[Document], readings: list[Reading]) -> list[Signal]:
    signals: list[Signal] = []

    def add(code: str, points: int, label: str, detail: str) -> None:
        signals.append(Signal(code, label, detail, points))

    share = facts.claim_amount / facts.coverage_left if facts.coverage_left > 0 else Decimal(99)
    if share > 1:
        add(
            "over_coverage",
            40,
            "More than the cover left",
            f"Only {money(facts.coverage_left)} of cover is left.",
        )
    elif share > Decimal("0.8"):
        add(
            "large_claim",
            20,
            "Uses most of the cover",
            f"The claim is {share:.0%} of the cover left.",
        )
    elif share > Decimal("0.5"):
        add("large_claim", 10, "Large claim", f"The claim is {share:.0%} of the cover left.")

    if facts.days_into_policy < 30:
        add(
            "early_claim",
            25,
            "Very soon after buying",
            f"It happened {facts.days_into_policy} days into the policy.",
        )
    elif facts.days_into_policy < 90:
        add(
            "early_claim",
            10,
            "Soon after buying",
            f"It happened {facts.days_into_policy} days into the policy.",
        )

    if facts.other_claims_last_year >= 3:
        add(
            "frequent_claims",
            20,
            "Frequent claims",
            f"{facts.other_claims_last_year} other claims in a year.",
        )
    elif facts.other_claims_last_year == 2:
        add("frequent_claims", 10, "Several recent claims", "2 other claims in a year.")

    if facts.same_incident_claims:
        add(
            "repeat_incident",
            25,
            "Same day as another claim",
            "This customer has another claim for that date.",
        )

    delay = (facts.filed_on - facts.incident_date).days
    if delay > 60:
        add("late_report", 10, "Reported late", f"It was reported {delay} days after it happened.")

    if facts.premium_overdue:
        add("premium_overdue", 10, "Premium overdue", "A premium on this policy hasn't been paid.")

    reused = sorted({c for d in documents for c in d.reused_in_claims})
    if reused:
        listed = ", ".join(f"#{c}" for c in reused[:5])
        add(
            "reused_document",
            50,
            "Document used before",
            f"The same file was sent with claim {listed}.",
        )

    if not documents:
        add("no_documents", 30, "No evidence", "No documents were sent with this claim.")
        return signals

    expected = EXPECTED_DOCUMENTS.get(facts.policy_type, set())
    if expected and not expected & {d.doc_type for d in documents}:
        add(
            "missing_document",
            10,
            "Usual document missing",
            f"Expected a {' or '.join(sorted(expected)).lower()}.",
        )

    readable = [r for r in readings if r.read_by != "nobody"]
    if not readable:
        add(
            "unreadable",
            15,
            "Documents couldn't be read",
            "Please open them and check them yourself.",
        )
        return signals

    amounts = [a for r in readable for a in r.amounts]
    claimed = float(facts.claim_amount)
    if not amounts:
        add("no_amount", 10, "No amount found", "None of the readable documents shows an amount.")
    elif max(max(amounts), sum(max(r.amounts) for r in readable if r.amounts)) < claimed * 0.95:
        add(
            "amount_mismatch",
            25,
            "Claim is more than the documents show",
            f"Claimed {money(facts.claim_amount)}, but the highest amount shown is {money(Decimal(str(max(amounts))))}.",
        )

    if not any(r.names_customer for r in readable):
        add(
            "name_missing",
            15,
            "Customer not named",
            f"No readable document names {facts.customer_name}.",
        )

    dates = [date.fromisoformat(d) for r in readable for d in r.dates]
    if dates and max(dates) < facts.incident_date:
        add(
            "dated_before",
            20,
            "Documents are older than the incident",
            f"The latest date shown is {max(dates):%d %b %Y}.",
        )

    concerns = [c for r in readings for c in r.concerns]
    if concerns:
        add(
            "ai_concern",
            min(10 * len(concerns), 20),
            "Gemini noticed something",
            " ".join(concerns[:3]),
        )

    return signals


def level_for(score: int) -> str:
    return "HIGH" if score >= 50 else "MEDIUM" if score >= 20 else "LOW"


def summarise(level: str, signals: list[Signal], readings: list[Reading]) -> str:
    read = sum(r.read_by != "nobody" for r in readings)
    opening = f"{read} of {len(readings)} documents could be read automatically."
    if not signals:
        return f"{opening} No concerns were found. Please open the documents before you decide."
    top = sorted(signals, key=lambda s: -s.points)[:3]
    reasons = "; ".join(s.label.lower() for s in top)
    advice = {
        "LOW": "These are minor points to check.",
        "MEDIUM": "Check these before you decide.",
        "HIGH": "Look into these carefully before you decide.",
    }[level]
    return f"{opening} Main points: {reasons}. {advice}"


def review_claim(facts: Facts, documents: list[Document], *, use_ai: bool = True) -> Review:
    readings = [read_document(d, facts.customer_name) for d in documents]
    ai_status, ai_summary = "not_configured", ""
    if ai.configured() and use_ai and documents:
        try:
            result = ai.review_documents(
                f"Insurance type: {facts.policy_type}\nCustomer: {facts.customer_name}\n"
                f"Incident date: {facts.incident_date}\nAmount claimed: {facts.claim_amount}\n"
                f"Customer's description: {facts.description}",
                [(d.mime_type, d.content) for d in documents],
            )
            _add_ai_readings(readings, result, facts.customer_name)
            ai_status, ai_summary = "used", result.summary.strip()[:1000]
        except Exception as e:  # the built-in checks still stand on their own
            logger.warning("Gemini review failed: %s", type(e).__name__)
            ai_status = "unavailable"

    signals = find_signals(facts, documents, readings)
    score = min(100, sum(s.points for s in signals))
    level = level_for(score)
    summary = summarise(level, signals, readings)
    if ai_summary:
        summary = f"{summary}\n\nWhat Gemini read: {ai_summary}"
    return Review(score, level, summary, signals, readings, ai_status)
