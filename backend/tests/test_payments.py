import uuid
from concurrent.futures import ThreadPoolExecutor


def unpaid(person):
    return next(p["policy_id"] for p in person.data("/policies") if p["status"] == "Pending")


def paid_count(db, policy_id):
    return db.value(
        "SELECT COUNT(*) FROM payment WHERE policy_id = %s AND status = 'Success'", (policy_id,)
    )


def test_declined_then_paid(sign_in, db, pay):
    amit, admin = sign_in("amit"), sign_in("admin")
    policy_id = unpaid(amit)
    before = admin.data("/admin/dashboard")
    agent_before = sign_in("rajesh").data("/agents/me")["total_commission_earned"]

    declined = pay(amit, policy_id, "4000000000000002")
    assert (declined.status_code, declined.json()["detail"]) == (402, "The card was declined.")
    assert amit.data(f"/policies/{policy_id}")["status"] == "Pending"
    assert (
        admin.data("/admin/dashboard")["kpis"]["total_revenue"] == before["kpis"]["total_revenue"]
    )

    key = str(uuid.uuid4())
    first, again = pay(amit, policy_id, key=key), pay(amit, policy_id, key=key)
    assert first.status_code == again.status_code == 200
    assert first.json()["data"] == again.json()["data"]  # a repeat returns the same payment
    assert paid_count(db, policy_id) == 1

    policy = amit.data(f"/policies/{policy_id}")
    assert policy["status"] == "Active" and policy["next_due_date"] is None
    assert [p["status"] for p in policy["payments"]] == ["Success", "Failed"]
    after = admin.data("/admin/dashboard")["kpis"]
    assert after["total_revenue"] == before["kpis"]["total_revenue"] + 8280
    earned = sign_in("rajesh").data("/agents/me")["total_commission_earned"] - agent_before
    assert round(earned, 2) == 703.80  # 8.5% of 8,280
    assert pay(amit, policy_id).status_code == 409  # fully paid


def test_real_card_numbers_are_refused_and_never_stored(sign_in, db, pay):
    amit = sign_in("amit")
    r = pay(amit, 1, "4111 1111 1111 1111")
    assert r.status_code == 400 and "test mode" in r.json()["detail"]
    assert db.value("SELECT COUNT(*) FROM payment WHERE card_last4 = '1111'") == 0


def test_cannot_pay_for_someone_else_or_too_early(sign_in, db, pay):
    assert pay(sign_in("sneha"), 1).status_code == 404
    db.run(
        "UPDATE policy SET start_date = DATE_SUB(CURDATE(), INTERVAL 100 DAY), "
        "end_date = DATE_ADD(start_date, INTERVAL 2 YEAR) WHERE policy_id = 1"
    )
    early = pay(sign_in("amit"), 1)
    assert early.status_code == 409 and "isn't due until" in early.json()["detail"]


def test_simultaneous_payments_charge_once(sign_in, db, pay):
    db.run("DELETE FROM commission_ledger WHERE policy_id = 7")
    db.run("DELETE FROM payment WHERE policy_id = 7")
    db.run("UPDATE policy SET status = 'Pending' WHERE policy_id = 7")
    people = [sign_in("vikram") for _ in range(6)]
    with ThreadPoolExecutor(6) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda p: pay(p, 7), people))
    assert codes == [200] + [409] * 5
    assert paid_count(db, 7) == 1


def test_leaderboard_matches_the_ledger(sign_in, db):
    """Commission used to be counted once per policy the agent had sold."""
    board = {a["agent_name"]: a for a in sign_in("admin").data("/admin/dashboard")["leaderboard"]}
    for name in ("Rajesh Sharma", "Priya Menon"):
        real = db.value(
            "SELECT SUM(l.amount) FROM commission_ledger l JOIN agent a USING (agent_id) WHERE a.name = %s",
            (name,),
        )
        assert board[name]["total_commission_earned"] == float(real)
