"""Tests run against a real MySQL server, in a database of their own."""

import os
import uuid

# Each parallel worker gets its own database.
os.environ["DB_NAME"] = TEST_DB = "ensurevault_test_" + os.getenv("PYTEST_XDIST_WORKER", "main")
os.environ["SECRET_KEY"] = "test-only-key-that-is-long-enough-to-use"
os.environ["GEMINI_API_KEY"] = ""  # never call the real service from a test

import mysql.connector  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from src.config import settings  # noqa: E402
from src.db_init import initialise  # noqa: E402
from src.demo_data import DEMO_PASSWORD, make_pdf  # noqa: E402
from src.main import app  # noqa: E402
from src.security import ai_requests, login_failures  # noqa: E402

PEOPLE = {
    "admin": "admin@ensurevault.com",
    "manager": "manager@ensurevault.com",
    "rajesh": "rajesh.sharma@ensurevault.com",
    "priya": "priya.menon@ensurevault.com",
    "amit": "amit.patel@email.com",
    "sneha": "sneha.iyer@email.com",
    "rohan": "rohan.deshmukh@email.com",
    "kavya": "kavya.nair@email.com",
    "vikram": "vikram.joshi@email.com",
}


@pytest.fixture(scope="session")
def api():
    initialise(TEST_DB, seed=False, reset=True)  # the app needs a database to connect to
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


class Database:
    def __init__(self):
        self.conn = mysql.connector.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=TEST_DB,
            autocommit=True,
        )

    def run(self, sql, params=()):
        with self.conn.cursor(dictionary=True, buffered=True) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall() if cursor.with_rows else cursor.rowcount

    def value(self, sql, params=()):
        return next(iter(self.run(sql, params)[0].values()))


@pytest.fixture(scope="module", autouse=True)
def fresh_database(api):
    """Every test file starts from the same demo data."""
    assert settings.DB_NAME == TEST_DB
    initialise(TEST_DB, seed=True, reset=True)


@pytest.fixture(autouse=True)
def fresh_limits():
    login_failures.clear()
    ai_requests.clear()


@pytest.fixture
def db(fresh_database):
    database = Database()
    yield database
    database.conn.close()


class Person:
    """A signed-in browser: its own cookies, same server."""

    def __init__(self, email=None, password=DEMO_PASSWORD):
        self.http = TestClient(
            app, base_url="http://testserver/api/v1", raise_server_exceptions=False
        )
        if email:
            r = self.post("/auth/login", json={"email": email, "password": password})
            assert r.status_code == 200, r.text

    def get(self, url, **kw):
        return self.http.get(url, **kw)

    def post(self, url, **kw):
        return self.http.post(url, **kw)

    def delete(self, url, **kw):
        return self.http.delete(url, **kw)

    def put(self, url, **kw):
        return self.http.put(url, **kw)

    def data(self, url, **kw):
        r = self.get(url, **kw)
        assert r.status_code == 200, r.text
        return r.json()["data"]


@pytest.fixture
def sign_in(api):
    return lambda who: Person(PEOPLE.get(who, who))


@pytest.fixture
def visitor(api):
    return Person()


@pytest.fixture
def as_person(api):
    return Person


@pytest.fixture
def pay():
    def _pay(person, policy_id, card="4242 4242 4242 4242", key=None):
        return person.post(
            "/payments/premium",
            json={
                "policy_id": policy_id,
                "card_number": card,
                "idempotency_key": key or str(uuid.uuid4()),
            },
        )

    return _pay


@pytest.fixture
def file_claim():
    def _claim(person, policy_id, incident_date, amount, files=None, **form):
        files = files or [("Medical Bill", "bill.pdf", make_pdf(["Total: Rs. 1,000"]))]
        return person.post(
            "/claims",
            data={
                "policy_id": policy_id,
                "incident_date": str(incident_date),
                "claim_amount": str(amount),
                "description": "A test claim for the suite.",
                "doc_types": [f[0] for f in files],
                **form,
            },
            files=[
                ("evidence", (name, content, "application/octet-stream"))
                for _, name, content in files
            ],
        )

    return _claim
