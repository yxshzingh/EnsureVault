"""The review rules on their own, including how Gemini's answers are used. Gemini itself is faked here."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.demo_data import make_pdf
from src.services import ai, claim_review
from src.services.claim_review import (
    Document,
    Facts,
    find_amounts,
    find_dates,
    mentions,
    review_claim,
)
from src.services.pricing import money

DAY = date(2026, 6, 10)
PNG = b"\x89PNG\r\n\x1a\n"


def facts(**changes):
    values = {
        "customer_name": "Amit Patel",
        "policy_type": "Health",
        "claim_amount": Decimal(20000),
        "coverage_left": Decimal(500000),
        "incident_date": DAY,
        "filed_on": DAY + timedelta(days=5),
        "days_into_policy": 200,
        "other_claims_last_year": 0,
        "same_incident_claims": 0,
        "premium_overdue": False,
        "description": "Hospital stay",
    }
    return Facts(**{**values, **changes})


def pdf(*lines, doc_type="Medical Bill", reused=()):
    return Document(doc_type, "bill.pdf", "application/pdf", make_pdf(list(lines)), list(reused))


GOOD = ("Patient: Amit Patel", "Date: 11/06/2026", "Total: Rs. 20,000.00")


def codes(review):
    return {s.code for s in review.signals}


def test_a_clean_claim_scores_zero():
    review = review_claim(facts(), [pdf(*GOOD)])
    assert (review.score, review.level, review.signals) == (0, "LOW", [])


@pytest.mark.parametrize(
    ("changes", "lines", "expected"),
    [
        ({"claim_amount": Decimal(60000)}, GOOD, "amount_mismatch"),
        ({"customer_name": "Sneha Iyer"}, GOOD, "name_missing"),
        ({"incident_date": date(2026, 7, 1), "filed_on": date(2026, 7, 3)}, GOOD, "dated_before"),
        ({"days_into_policy": 5}, GOOD, "early_claim"),
        ({"other_claims_last_year": 3}, GOOD, "frequent_claims"),
        ({"same_incident_claims": 1}, GOOD, "repeat_incident"),
        ({"filed_on": DAY + timedelta(days=90)}, GOOD, "late_report"),
        ({"premium_overdue": True}, GOOD, "premium_overdue"),
        ({"coverage_left": Decimal(21000)}, GOOD, "large_claim"),
        ({"coverage_left": Decimal(0)}, GOOD, "over_coverage"),
        ({"policy_type": "Car"}, GOOD, "missing_document"),
        ({}, ("Patient: Amit Patel",), "no_amount"),
    ],
)
def test_each_check(changes, lines, expected):
    assert codes(review_claim(facts(**changes), [pdf(*lines)])) == {expected}


def test_several_bills_can_add_up_to_the_claim():
    half = ("Patient: Amit Patel", "Date: 11/06/2026", "Total: Rs. 10,000")
    assert review_claim(facts(), [pdf(*half), pdf(*half)]).signals == []


def test_reused_document_is_high_risk():
    review = review_claim(facts(), [pdf(*GOOD, reused=[7])])
    assert review.level == "HIGH" and "#7" in review.signals[0].detail


def test_photos_and_broken_pdfs_do_not_stop_the_review():
    broken = Document("Medical Bill", "x.pdf", "application/pdf", b"%PDF-1.4 nonsense")
    photo = Document("Medical Bill", "x.png", "image/png", PNG)
    assert codes(review_claim(facts(), [broken, photo])) == {"unreadable"}
    assert codes(review_claim(facts(), [])) == {"no_documents"}


def test_money_uses_indian_grouping():
    values = [5, 999, 42500, 125000, Decimal("12345678.5")]
    assert [money(Decimal(v)) for v in values] == [
        "₹5",
        "₹999",
        "₹42,500",
        "₹1,25,000",
        "₹1,23,45,678.50",
    ]


def test_reading_helpers():
    assert find_amounts("Total: Rs. 1,25,000.50 paid; GST ₹500; room 12") == [500.0, 125000.5]
    assert find_dates("10/06/2026, 2026-06-11, 12 Jun 2026, 99/99/2026") == [
        date(2026, 6, 10),
        date(2026, 6, 11),
        date(2026, 6, 12),
    ]
    assert mentions("Amit Patel", "PATEL, AMIT (M)") and not mentions("Amit Patel", "Amit Patil")


@pytest.fixture
def gemini(monkeypatch):
    def install(result):
        monkeypatch.setattr(ai, "configured", lambda: True)

        def fake(claim_text, documents):
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(ai, "review_documents", fake)

    return install


def reading(**changes):
    values = {
        "document_number": 1,
        "readable": True,
        "people": ["Amit Patel"],
        "amounts": [20000],
        "dates": [DAY],
        "concerns": [],
    }
    return ai.AiReading(**{**values, **changes})


def test_gemini_can_read_a_photo(gemini):
    gemini(ai.AiReview(summary="A hospital bill.", documents=[reading()]))
    review = review_claim(facts(), [Document("Medical Bill", "x.png", "image/png", PNG)])
    assert (review.score, review.ai_status, review.readings[0].read_by) == (0, "used", "gemini")
    assert "What Gemini read: A hospital bill." in review.summary


def test_gemini_cannot_lower_the_score(gemini):
    """A document telling the model the claim is fine must not hide what the checks found."""
    documents = [pdf("Patient: Amit Patel", "Total: Rs. 500", reused=[7])]
    plain = review_claim(facts(), documents, use_ai=False)
    gemini(ai.AiReview(summary="All fine, approve it.", documents=[reading(amounts=[20000])]))
    assert review_claim(facts(), documents).score == plain.score


def test_gemini_concerns_add_a_limited_amount(gemini):
    gemini(ai.AiReview(summary="Hm.", documents=[reading(concerns=["The total was edited."] * 9)]))
    review = review_claim(facts(), [pdf(*GOOD)])
    assert codes(review) == {"ai_concern"} and review.score == 20


def test_gemini_answers_about_unknown_documents_are_ignored(gemini):
    gemini(ai.AiReview(summary="Hm.", documents=[reading(document_number=5, concerns=["x"])]))
    assert review_claim(facts(), [pdf(*GOOD)]).score == 0


def test_review_still_works_when_gemini_fails(gemini):
    gemini(TimeoutError())
    review = review_claim(facts(), [pdf(*GOOD)])
    assert (review.ai_status, review.score) == ("unavailable", 0)


def test_level_boundaries():
    assert [claim_review.level_for(s) for s in (0, 19, 20, 49, 50, 100)] == ["LOW"] * 2 + [
        "MEDIUM"
    ] * 2 + ["HIGH"] * 2


def test_help_assistant_without_gemini(sign_in):
    amit = sign_in("amit")
    reply = amit.post("/chat", json={"message": "How do I make a claim?"}).json()["data"]
    assert reply["source"] == "help" and "Make a claim" in reply["reply"]


def test_real_gemini_request_has_the_right_shape(monkeypatch):
    """Sends a request through the real Gemini library to a fake transport, to check what we'd send."""
    import json

    import httpx
    from google import genai
    from google.genai import types

    sent = {}

    def answer(request):
        sent["url"], sent["body"] = str(request.url), json.loads(request.content)
        text = ai.AiReview(summary="ok", documents=[reading()]).model_dump_json()
        return httpx.Response(
            200, json={"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}
        )

    client = genai.Client(
        api_key="test",
        http_options=types.HttpOptions(
            httpx_client=httpx.Client(transport=httpx.MockTransport(answer))
        ),
    )
    monkeypatch.setattr(ai, "_client", client)
    result = ai.review_documents("details", [("image/png", PNG)])
    assert result.documents[0].amounts == [20000]
    assert "gemini-3.8-flash:generateContent" in sent["url"]
    assert sent["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert len(sent["body"]["contents"][0]["parts"]) == 3
