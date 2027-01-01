import pytest
from conftest import PEOPLE

from src.demo_data import DEMO_PASSWORD
from src.main import app
from src.security import COOKIE_NAME


@pytest.mark.parametrize("email", PEOPLE.values())
def test_wrong_password_is_refused(visitor, email):
    r = visitor.post("/auth/login", json={"email": email, "password": "anything"})
    assert r.status_code == 401
    assert COOKIE_NAME not in r.cookies


def test_sign_in_and_out(sign_in):
    amit = sign_in("amit")
    me = amit.data("/auth/me")
    assert (me["name"], me["role"], me["kyc_status"]) == ("Amit Patel", "customer", "Verified")
    amit.post("/auth/logout")
    assert amit.get("/auth/me").status_code == 401


def test_cookie_is_hidden_from_scripts_and_other_sites(visitor):
    r = visitor.post("/auth/login", json={"email": PEOPLE["amit"], "password": DEMO_PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_forged_cookie_is_refused(visitor):
    import jwt

    forged = jwt.encode(
        {"sub": "1", "ver": 1, "exp": 9999999999}, "a-different-key-entirely-not-ours!!", "HS256"
    )
    visitor.http.cookies.set(COOKIE_NAME, forged)
    assert visitor.get("/auth/me").status_code == 401


def test_repeated_failures_are_slowed_down(visitor):
    for _ in range(8):
        visitor.post("/auth/login", json={"email": PEOPLE["rohan"], "password": "nope-nope"})
    r = visitor.post("/auth/login", json={"email": PEOPLE["rohan"], "password": DEMO_PASSWORD})
    assert r.status_code == 429


PUBLIC = {
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("POST", "/api/v1/auth/register"),
    ("GET", "/api/v1/policy-types"),
}


def test_every_other_address_needs_a_sign_in(api):
    """Walks the real API description, so a new unprotected address fails this test."""
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if not path.startswith("/api") or (method.upper(), path) in PUBLIC:
                continue
            url = path
            for name in (
                "policy_id",
                "claim_id",
                "doc_id",
                "type_id",
                "nom_id",
                "request_id",
                "submission_id",
            ):
                url = url.replace("{" + name + "}", "1")
            api.cookies.clear()
            assert api.request(method.upper(), url).status_code == 401, (method, path)
            checked += 1
    assert checked > 25


@pytest.mark.parametrize(
    ("who", "method", "url"),
    [
        ("amit", "get", "/admin/dashboard"),
        ("rajesh", "get", "/admin/dashboard"),
        ("manager", "get", "/admin/audit-log"),
        ("amit", "post", "/claims/1/review"),
        ("admin", "post", "/claims/1/review"),
        ("amit", "get", "/kyc/pending"),
        ("manager", "get", "/kyc/pending"),
        ("manager", "get", "/kyc/1/file"),
        ("rajesh", "post", "/policies/1/cancel"),
        ("amit", "get", "/agents/me"),
        ("manager", "get", "/policies/requests"),
    ],
)
def test_roles_cannot_do_each_others_jobs(sign_in, who, method, url):
    assert getattr(sign_in(who), method)(url).status_code == 403


def test_customers_and_agents_only_see_their_own(sign_in, db):
    sneha, priya = sign_in("sneha"), sign_in("priya")
    assert {p["customer_name"] for p in sneha.data("/policies")} == {"Sneha Iyer"}
    assert {p["customer_name"] for p in priya.data("/policies")} == {
        "Rohan Deshmukh",
        "Vikram Joshi",
    }
    assert {c["customer_name"] for c in sneha.data("/claims")} == {"Sneha Iyer"}
    amit_policy, amit_claim = 1, 1
    for person in (sneha, priya):
        assert person.get(f"/policies/{amit_policy}").status_code == 404
        assert person.get(f"/claims/{amit_claim}").status_code == 404
        assert person.get(f"/claims/{amit_claim}/documents/1").status_code == 404
    assert {p["policy_id"] for p in sneha.data("/payments")}.isdisjoint({1, 2, 3})


def test_register_then_sign_in(visitor, as_person):
    body = {"name": "Asha Rao", "email": "Asha@Email.com", "password": "long-enough-1"}
    assert visitor.post("/auth/register", json=body).status_code == 201
    assert visitor.post("/auth/register", json=body).status_code == 409
    me = as_person("asha@email.com", "long-enough-1").data("/auth/me")
    assert (me["role"], me["kyc_status"]) == ("customer", "Pending")


def test_register_rejects_bad_input(visitor):
    bad = {"name": "Mallory", "email": "m@email.com", "password": "short"}
    r = visitor.post("/auth/register", json=bad)
    assert r.status_code == 422 and "short" not in r.json()["detail"].replace("at least", "")
    staff = {"name": "Mallory", "email": "m@ensurevault.com", "password": "long-enough-1"}
    assert visitor.post("/auth/register", json=staff).status_code == 400


def test_staff_accounts_must_replace_the_temporary_password(sign_in, as_person):
    created = sign_in("admin").post(
        "/admin/claims-managers",
        json={
            "name": "Zed Rao",
            "email": "zed@ensurevault.com",
            "region": "Goa",
            "specialization": "Car",
        },
    )
    assert created.status_code == 201
    temporary = created.json()["data"]["temporary_password"]
    zed = as_person("zed@ensurevault.com", temporary)
    other_device = as_person("zed@ensurevault.com", temporary)
    assert zed.get("/claims").status_code == 403
    change = {"current_password": temporary, "new_password": "my-own-password"}
    assert zed.post("/auth/change-password", json=change).status_code == 200
    assert zed.get("/claims").status_code == 200
    assert other_device.get("/auth/me").status_code == 401  # signed out by the change


def test_new_agent_and_their_customer_can_sign_in(sign_in, as_person):
    body = {
        "name": "Dev Shah",
        "email": "dev@ensurevault.com",
        "region": "Gujarat",
        "commission_rate": 5,
    }
    password = sign_in("admin").post("/agents", json=body).json()["data"]["temporary_password"]
    dev = as_person("dev@ensurevault.com", password)
    dev.post(
        "/auth/change-password",
        json={"current_password": password, "new_password": "my-own-password"},
    )
    made = dev.post(
        "/agents/me/customers", json={"name": "Isha Jain", "email": "isha@email.com"}
    ).json()["data"]
    assert [c["full_name"] for c in dev.data("/agents/me/customers")] == ["Isha Jain"]
    assert as_person("isha@email.com", made["temporary_password"]).data("/auth/me")[
        "must_change_password"
    ]
