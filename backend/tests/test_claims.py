from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from src.demo_data import make_pdf

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


@pytest.fixture
def today(db):
    return db.value("SELECT CURDATE()")


@pytest.fixture
def fresh(db):
    """Let the same policy be claimed on again, as if a day had passed."""
    return lambda: db.run("UPDATE claim SET created_at = DATE_SUB(created_at, INTERVAL 2 DAY)")


def bill(amount, name="Sneha Iyer", day=None):
    return make_pdf(
        [f"Patient: {name}", f"Date: {day:%d/%m/%Y}" if day else "", f"Total: Rs. {amount:,}"]
    )


def decide(manager, claim_id, status="Approved", **extra):
    return manager.post(f"/claims/{claim_id}/decision", json={"status": status, **extra})


def reserve(db):
    return db.value("SELECT balance FROM company_reserve")


def test_claims_over_the_limit_are_refused(sign_in, file_claim, today, fresh):
    """A 900,000 claim used to be approved on a policy that covers 500,000."""
    fresh()
    r = file_claim(sign_in("sneha"), 4, today - timedelta(days=3), 900000)
    assert r.status_code == 400 and "₹5,00,000" in r.json()["detail"]


def test_dates_outside_cover_are_refused(sign_in, file_claim, today):
    sneha = sign_in("sneha")
    assert file_claim(sneha, 4, today + timedelta(days=1), 100).status_code == 400
    assert file_claim(sneha, 4, today - timedelta(days=400), 100).status_code == 400
    assert (
        file_claim(sneha, 5, today - timedelta(days=3), 100).status_code == 400
    )  # expired by then


def test_expired_policy_still_covers_earlier_incidents(sign_in, file_claim, today):
    assert file_claim(sign_in("sneha"), 5, today - timedelta(days=300), 100).status_code == 201


def test_claims_need_their_own_paid_policy_and_real_files(sign_in, file_claim, today, fresh):
    fresh()
    amit, day = sign_in("amit"), today - timedelta(days=3)
    assert file_claim(sign_in("sneha"), 1, day, 100).status_code == 404
    assert file_claim(amit, 3, day, 100).status_code == 409  # not paid for
    fake = [("Medical Bill", "bill.pdf", b"not really a pdf")]
    assert file_claim(amit, 1, day, 100, files=fake).status_code == 415
    assert file_claim(amit, 1, day, 100, files=[("Other", "a.png", PNG)] * 6).status_code == 400
    assert amit.post("/claims", data={"policy_id": 1}).status_code == 422


def test_evidence_is_stored_and_private(sign_in, file_claim, today, fresh):
    fresh()
    rohan, content = sign_in("rohan"), bill(500, "Rohan Deshmukh")
    made = file_claim(
        rohan,
        6,
        today - timedelta(days=2),
        500,
        files=[("Repair Estimate", "../../etc/re port.pdf", content)],
    )
    claim_id = made.json()["data"]["claim_id"]
    doc = rohan.data(f"/claims/{claim_id}")["documents"][0]
    assert doc["original_name"] == "re port.pdf"
    url = f"/claims/{claim_id}/documents/{doc['doc_id']}"
    assert rohan.get(url).content == content
    assert sign_in("manager").get(url).status_code == 200
    assert sign_in("amit").get(url).status_code == 404
    again = file_claim(rohan, 6, today - timedelta(days=2), 500)
    assert again.status_code == 409  # one claim a day per policy


def test_decision_flow_pays_once_and_is_logged(sign_in, db):
    manager, before = sign_in("manager"), reserve(db)
    claim_id = next(c["claim_id"] for c in manager.data("/claims") if c["claim_amount"] == 42500)
    assert decide(manager, claim_id).status_code == 409  # review first
    review = manager.post(f"/claims/{claim_id}/review").json()["data"]
    assert (review["risk_level"], review["ai_status"]) == ("LOW", "not_configured")
    assert manager.data(f"/claims/{claim_id}")["status"] == "Under Review"
    assert decide(manager, claim_id).status_code == 200
    assert decide(manager, claim_id).status_code == 409
    assert reserve(db) == before - 42500
    payouts = db.run("SELECT amount FROM payment WHERE claim_id = %s", (claim_id,))
    assert [float(p["amount"]) for p in payouts] == [42500]
    log = sign_in("admin").data("/admin/audit-log", params={"entity": "claim"})
    mine = [e for e in log if e["entity_id"] == claim_id]
    assert [e["action"] for e in mine] == ["approved_claim", "reviewed_claim"]
    assert mine[0]["actor_name"] == "Neha Kulkarni"


def test_high_risk_needs_a_note_and_rejection_needs_a_reason(sign_in, db):
    manager = sign_in("manager")
    claim_id = next(
        c["claim_id"] for c in manager.data("/claims") if c["customer_name"] == "Vikram Joshi"
    )
    review = manager.post(f"/claims/{claim_id}/review").json()["data"]
    assert review["risk_level"] == "HIGH"
    assert "reused_document" in [s["code"] for s in review["signals"]]
    assert decide(manager, claim_id).status_code == 400
    assert decide(manager, claim_id, "Rejected").status_code == 422
    assert (
        decide(
            manager, claim_id, "Rejected", rejection_reason="The bill was for someone else."
        ).status_code
        == 200
    )
    vikram = sign_in("vikram").data(f"/claims/{claim_id}")
    assert vikram["rejection_reason"] == "The bill was for someone else."
    assert "review" not in vikram  # customers don't see the risk score


def test_cover_cannot_be_used_twice(sign_in, file_claim, db, today, fresh):
    """Two claims that fit alone but not together: only one may be paid, even at the same moment."""
    priya_customer, ids = sign_in("rohan"), []
    for _ in range(2):
        fresh()
        made = file_claim(priya_customer, 6, today - timedelta(days=5), 200000)
        assert made.status_code == 201, made.text
        ids.append(made.json()["data"]["claim_id"])
    managers, before = [sign_in("manager"), sign_in("manager")], reserve(db)
    for claim_id in ids:
        managers[0].post(f"/claims/{claim_id}/review")
    note = "Checked with the garage by phone."
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(
            pool.map(
                lambda a: decide(a[0], a[1], note=note).status_code, zip(managers, ids, strict=True)
            )
        )
    assert codes == [200, 409]
    assert reserve(db) == before - 200000


def test_failed_payout_changes_nothing(sign_in, file_claim, db, today, fresh):
    fresh()
    claim_id = file_claim(sign_in("amit"), 1, today - timedelta(days=5), 300000).json()["data"][
        "claim_id"
    ]
    manager = sign_in("manager")
    manager.post(f"/claims/{claim_id}/review")
    balance = reserve(db)
    db.run("UPDATE company_reserve SET balance = 10")
    assert decide(manager, claim_id, note="Approving this one today.").status_code == 409
    assert reserve(db) == 10
    assert manager.data(f"/claims/{claim_id}")["status"] == "Under Review"
    assert db.run("SELECT 1 FROM payment WHERE claim_id = %s", (claim_id,)) == []
    db.run("UPDATE company_reserve SET balance = %s", (balance,))


def test_filters(sign_in):
    manager = sign_in("manager")
    karnataka = manager.data("/claims", params={"region": "Karnataka"})
    assert {c["region"] for c in karnataka} == {"Karnataka"}
    open_only = manager.data("/claims", params={"status": ["Pending", "Under Review"]})
    assert {c["status"] for c in open_only} <= {"Pending", "Under Review"}
    assert manager.get("/claims", params={"status": "x"}).status_code == 422


def test_audit_log_cannot_be_edited(sign_in, db):
    import mysql.connector

    sign_in("admin")
    for sql in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log"):
        with pytest.raises(mysql.connector.Error, match="cannot be changed"):
            db.run(sql)
