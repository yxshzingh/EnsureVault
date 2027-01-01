from datetime import date, timedelta

from src.demo_data import make_pdf

PDF = make_pdf(["ID"])


def send_id(person, content=PDF, name="id.pdf", id_type="PAN"):
    return person.post("/kyc", data={"id_type": id_type}, files={"file": (name, content)})


def ask(person, type_id=1, start=None, years=1, **extra):
    start = start or date.today()
    return person.post(
        "/policies/requests",
        json={"type_id": type_id, "start_date": str(start), "term_years": years, **extra},
    )


def test_a_new_customer_can_go_all_the_way_to_cover(visitor, sign_in, as_person, pay):
    """The path that used to be impossible: sign up, get verified, buy, pay, be covered."""
    account = {"name": "Asha Rao", "email": "asha@email.com", "password": "long-enough-1"}
    visitor.post("/auth/register", json=account)
    asha = as_person(account["email"], account["password"])
    assert ask(asha).status_code == 409  # not verified yet

    assert send_id(asha).status_code == 201
    agents = [sign_in("rajesh"), sign_in("priya")]
    agent = next(
        a for a in agents if any(k["customer_name"] == "Asha Rao" for k in a.data("/kyc/pending"))
    )
    submission = next(k for k in agent.data("/kyc/pending") if k["customer_name"] == "Asha Rao")
    opened = agent.get(f"/kyc/{submission['submission_id']}/file")
    assert opened.content == PDF and opened.headers["x-content-type-options"] == "nosniff"
    assert (
        agent.post(
            f"/kyc/{submission['submission_id']}/decision", json={"status": "Verified"}
        ).status_code
        == 200
    )

    made = ask(asha)
    assert made.status_code == 201, made.text
    approved = agent.post(f"/policies/requests/{made.json()['data']['request_id']}/approve")
    policy_id = approved.json()["data"]["policy_id"]  # used to come back empty
    assert asha.data(f"/policies/{policy_id}")["status"] == "Pending"
    assert pay(asha, policy_id).status_code == 200
    assert asha.data(f"/policies/{policy_id}")["status"] == "Active"


def test_rejected_identity_can_be_sent_again(sign_in):
    kavya, rajesh = sign_in("kavya"), sign_in("rajesh")
    assert send_id(kavya).status_code == 409  # one is already waiting
    waiting = rajesh.data("/kyc/pending")[0]["submission_id"]
    assert rajesh.post(f"/kyc/{waiting}/decision", json={"status": "Rejected"}).status_code == 422
    body = {"status": "Rejected", "rejection_reason": "The photo is too blurry."}
    assert sign_in("priya").post(f"/kyc/{waiting}/decision", json=body).status_code == 404
    assert rajesh.post(f"/kyc/{waiting}/decision", json=body).status_code == 200
    assert rajesh.post(f"/kyc/{waiting}/decision", json=body).status_code == 409
    status = kavya.data("/kyc/me")
    assert (
        status["kyc_status"] == "Rejected"
        and status["latest"]["rejection_reason"] == body["rejection_reason"]
    )
    assert send_id(kavya).status_code == 201


def test_unsafe_files_are_refused(sign_in):
    kavya = sign_in("kavya")
    assert send_id(kavya, b"<script>alert(1)</script>", "id.pdf").status_code == 415
    assert send_id(kavya, b"").status_code == 400
    assert send_id(kavya, b"%PDF-" + b"0" * (5 * 1024 * 1024)).status_code == 413


def test_customers_cannot_set_their_own_price(sign_in):
    amit = sign_in("amit")
    quote = amit.post("/premium/calculate", json={"type_id": 1}).json()["data"]
    assert quote["calculated_premium"] == 5750  # 5,000 plus 15% for two earlier claims
    made = ask(amit, premium_amount=1)
    assert made.json()["data"]["premium_amount"] == 5750


def test_request_rules(sign_in, db):
    sneha = sign_in("sneha")
    today = db.value("SELECT CURDATE()")
    assert ask(sneha, start=today - timedelta(days=1)).status_code == 400
    assert ask(sneha, start=today + timedelta(days=800)).status_code == 400
    assert ask(sneha, years=6).status_code == 422
    assert ask(sneha, type_id=99).status_code == 404
    assert ask(sneha).status_code == 201
    assert ask(sneha).status_code == 409  # already waiting


def test_only_the_customers_own_agent_can_decide(sign_in):
    request_id = ask(sign_in("rohan"), type_id=3).json()["data"]["request_id"]
    reason = {"rejection_reason": "Please talk to me first."}
    assert sign_in("rajesh").post(f"/policies/requests/{request_id}/approve").status_code == 404
    priya = sign_in("priya")
    assert priya.post(f"/policies/requests/{request_id}/reject", json=reason).status_code == 200
    assert priya.post(f"/policies/requests/{request_id}/approve").status_code == 409


def test_old_policies_count_as_expired(sign_in, db):
    """The stored status still says Active; what people see must not."""
    policy = next(p for p in sign_in("sneha").data("/policies") if p["type_name"] == "Home")
    assert (
        db.value("SELECT status FROM policy WHERE policy_id = %s", (policy["policy_id"],))
        == "Active"
    )
    assert policy["status"] == "Expired" and policy["next_due_date"] is None


def test_beneficiary_shares_are_per_policy(sign_in):
    amit = sign_in("amit")
    new = {"nominee_name": "Ria Patel", "relation": "Daughter", "share_percent": 50}
    assert (
        amit.post("/policies/nominees", json={**new, "policy_id": 1}).status_code == 400
    )  # already at 100%
    added = amit.post("/policies/nominees", json={**new, "policy_id": 2})
    assert added.status_code == 201
    sneha = sign_in("sneha")
    assert sneha.post("/policies/nominees", json={**new, "policy_id": 2}).status_code == 404
    nom_id = added.json()["data"]["nom_id"]
    assert sneha.delete(f"/policies/nominees/{nom_id}").status_code == 404
    assert amit.delete(f"/policies/nominees/{nom_id}").status_code == 200


def test_plan_prices_and_cancelling(sign_in):
    admin = sign_in("admin")
    assert admin.put("/policy-types/2", json={"base_premium": 3600}).status_code == 200
    assert admin.delete("/policy-types/2").status_code == 409  # in use
    made = admin.post(
        "/policy-types", json={"type_name": "Car", "base_premium": 9000, "max_coverage": 900000}
    )
    assert admin.delete(f"/policy-types/{made.json()['data']['type_id']}").status_code == 200
    assert admin.post("/policies/6/cancel").status_code == 200
    assert admin.post("/policies/6/cancel").status_code == 409
