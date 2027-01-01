import json
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile
from mysql.connector.errors import DatabaseError
from pydantic import BaseModel, StringConstraints, model_validator

from src.database import fetch_all, fetch_one, transaction
from src.models.common import APIResponse, Money, Reason, ok
from src.security import (
    CurrentUser,
    Customer,
    Db,
    Manager,
    User,
    ai_requests,
    ownership_filter,
)
from src.services import ai, audit, files
from src.services.claim_review import Document, Facts, review_claim
from src.services.pricing import money

router = APIRouter(prefix="/claims", tags=["Claims"])

MAX_FILES = 5
OPEN = ("Pending", "Under Review")
DocType = Literal[
    "Medical Bill",
    "Medical Report",
    "Police Report",
    "Repair Estimate",
    "Incident Photo",
    "ID Proof",
    "Other",
]
ClaimStatus = Literal["Pending", "Under Review", "Approved", "Rejected"]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)
]

CLAIM_COLUMNS = """
    cl.claim_id, cl.policy_id, cl.incident_date, cl.claim_amount, cl.status, cl.description,
    cl.rejection_reason, cl.created_at, cl.decided_at, o.customer_id, o.customer_name,
    o.type_name AS policy_type, o.region, o.max_coverage, o.coverage_used
"""
CLAIM_FROM = "FROM claim cl JOIN policy_overview o ON o.policy_id = cl.policy_id"


class ClaimDecision(BaseModel):
    status: Literal["Approved", "Rejected"]
    rejection_reason: Reason | None = None
    note: Reason | None = None

    @model_validator(mode="after")
    def _reason_needed(self):
        if self.status == "Rejected" and not self.rejection_reason:
            raise ValueError("Give a reason when rejecting a claim.")
        return self


def _find_claim(db: Db, claim_id: int, user: User) -> dict[str, Any]:
    scope, params = ownership_filter(user, "o.customer_id", "o.agent_id")
    row = fetch_one(
        db,
        f"SELECT {CLAIM_COLUMNS} {CLAIM_FROM} WHERE cl.claim_id = %s AND {scope}",
        [claim_id, *params],
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Claim not found.")
    return row


@router.get("", summary="Claims you can see, newest first")
def list_claims(
    user: CurrentUser,
    db: Db,
    status: Annotated[list[ClaimStatus] | None, Query()] = None,
    region: Annotated[str | None, Query(max_length=100)] = None,
    policy_type: Annotated[str | None, Query(max_length=20)] = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> APIResponse:
    scope, params = ownership_filter(user, "o.customer_id", "o.agent_id")
    conditions = [scope]
    if status:
        conditions.append(f"cl.status IN ({', '.join(['%s'] * len(status))})")
        params.extend(status)
    for value, condition in (
        (region, "o.region = %s"),
        (policy_type, "o.type_name = %s"),
        (start_date, "cl.incident_date >= %s"),
        (end_date, "cl.incident_date <= %s"),
    ):
        if value:
            conditions.append(condition)
            params.append(value)
    return ok(
        fetch_all(
            db,
            f"SELECT {CLAIM_COLUMNS} {CLAIM_FROM} WHERE {' AND '.join(conditions)} "
            "ORDER BY cl.claim_id DESC LIMIT 500",
            params,
        )
    )


@router.post("", status_code=201, summary="Make a claim with evidence")
def create_claim(
    user: Customer,
    db: Db,
    policy_id: Annotated[int, Form(gt=0)],
    incident_date: Annotated[date, Form()],
    claim_amount: Annotated[Money, Form()],
    description: Annotated[Description, Form()],
    doc_types: Annotated[list[DocType], Form()],
    evidence: Annotated[list[UploadFile], File()],
) -> APIResponse:
    if len(evidence) != len(doc_types):
        raise HTTPException(status_code=400, detail="Say what kind of document each file is.")
    if len(evidence) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"You can send up to {MAX_FILES} files.")
    checked = [files.check_upload(f) for f in evidence]

    with transaction(db) as cursor:
        # Lock first: two claims at once must not both fit in the same remaining cover.
        cursor.execute(
            "SELECT 1 FROM policy WHERE policy_id = %s AND customer_id = %s FOR UPDATE",
            (policy_id, user.customer_id),
        )
        if cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Policy not found.")
        cursor.execute(
            "SELECT status, start_date, end_date, premiums_paid, max_coverage - coverage_used AS cover_left, "
            "CURDATE() AS today FROM policy_overview WHERE policy_id = %s",
            (policy_id,),
        )
        policy = cursor.fetchone()
        # Expired is fine when the incident happened while cover was running.
        if policy["status"] not in ("Active", "Expired") or not policy["premiums_paid"]:
            raise HTTPException(
                status_code=409, detail="You can only claim on a policy you've paid for."
            )
        if incident_date > policy["today"]:
            raise HTTPException(status_code=400, detail="The incident date can't be in the future.")
        if not policy["start_date"] <= incident_date <= policy["end_date"]:
            raise HTTPException(status_code=400, detail="This policy didn't cover that date.")
        if claim_amount > policy["cover_left"]:
            raise HTTPException(
                status_code=400,
                detail=f"This policy has {money(policy['cover_left'])} of cover left.",
            )
        try:
            cursor.execute(
                "INSERT INTO claim (policy_id, incident_date, claim_amount, description) VALUES (%s, %s, %s, %s)",
                (policy_id, incident_date, claim_amount, description),
            )
        except DatabaseError as e:
            if e.sqlstate == "45000":
                raise HTTPException(
                    status_code=409,
                    detail="You've already claimed on this policy in the last 24 hours.",
                ) from e
            raise
        claim_id = cursor.lastrowid
        for doc_type, file in zip(doc_types, checked, strict=True):
            cursor.execute(
                "INSERT INTO document (claim_id, doc_type, file_id) VALUES (%s, %s, %s)",
                (claim_id, doc_type, files.store(cursor, file)),
            )
        audit.record(
            cursor, user, "filed_claim", "claim", claim_id, amount=claim_amount, files=len(checked)
        )
    return ok({"claim_id": claim_id}, "Claim sent")


@router.get("/{claim_id}", summary="A claim with its evidence")
def get_claim(claim_id: int, user: CurrentUser, db: Db) -> APIResponse:
    claim = _find_claim(db, claim_id, user)
    claim["documents"] = fetch_all(
        db,
        "SELECT d.doc_id, d.doc_type, f.original_name, f.mime_type, f.size_bytes FROM document d "
        "JOIN stored_file f ON f.file_id = d.file_id WHERE d.claim_id = %s ORDER BY d.doc_id",
        (claim_id,),
    )
    if user.role in ("claims_manager", "admin"):
        claim["review"] = _latest_review(db, claim_id)
    return ok(claim)


@router.get("/{claim_id}/documents/{doc_id}", summary="Open a piece of evidence")
def open_document(claim_id: int, doc_id: int, user: CurrentUser, db: Db) -> Response:
    _find_claim(db, claim_id, user)
    return files.as_response(
        fetch_one(
            db,
            "SELECT f.* FROM document d JOIN stored_file f ON f.file_id = d.file_id "
            "WHERE d.claim_id = %s AND d.doc_id = %s",
            (claim_id, doc_id),
        )
    )


def _latest_review(db: Db, claim_id: int) -> dict[str, Any] | None:
    row = fetch_one(
        db,
        "SELECT review_id, risk_score, risk_level, summary, signals, readings, ai_status, created_at "
        "FROM claim_review WHERE claim_id = %s ORDER BY review_id DESC LIMIT 1",
        (claim_id,),
    )
    if row:
        row["signals"], row["readings"] = json.loads(row["signals"]), json.loads(row["readings"])
    return row


def _gather(db: Db, claim: dict[str, Any]) -> tuple[Facts, list[Document]]:
    claim_id = claim["claim_id"]
    extra = fetch_one(
        db,
        """
        SELECT DATEDIFF(cl.incident_date, o.start_date) AS days_into_policy,
               DATE(cl.created_at) AS filed_on,
               (o.next_due_date IS NOT NULL AND o.next_due_date < CURDATE()) AS premium_overdue,
               (SELECT COUNT(*) FROM claim x JOIN policy p ON p.policy_id = x.policy_id
                 WHERE p.customer_id = o.customer_id AND x.claim_id <> cl.claim_id
                   AND x.created_at >= DATE_SUB(cl.created_at, INTERVAL 1 YEAR)
                   AND x.created_at <= cl.created_at) AS other_claims,
               (SELECT COUNT(*) FROM claim x JOIN policy p ON p.policy_id = x.policy_id
                 WHERE p.customer_id = o.customer_id AND x.claim_id <> cl.claim_id
                   AND x.incident_date = cl.incident_date) AS same_incident
        FROM claim cl JOIN policy_overview o ON o.policy_id = cl.policy_id WHERE cl.claim_id = %s
        """,
        (claim_id,),
    )
    facts = Facts(
        customer_name=claim["customer_name"],
        policy_type=claim["policy_type"],
        claim_amount=claim["claim_amount"],
        coverage_left=claim["max_coverage"] - claim["coverage_used"],
        incident_date=claim["incident_date"],
        filed_on=extra["filed_on"],
        days_into_policy=extra["days_into_policy"],
        other_claims_last_year=extra["other_claims"],
        same_incident_claims=extra["same_incident"],
        premium_overdue=bool(extra["premium_overdue"]),
        description=claim["description"],
    )
    documents = []
    for row in fetch_all(
        db,
        "SELECT d.doc_type, f.original_name, f.mime_type, f.content, f.sha256 FROM document d "
        "JOIN stored_file f ON f.file_id = d.file_id WHERE d.claim_id = %s ORDER BY d.doc_id",
        (claim_id,),
    ):
        reused = fetch_all(
            db,
            "SELECT DISTINCT d.claim_id FROM document d JOIN stored_file f ON f.file_id = d.file_id "
            "WHERE f.sha256 = %s AND d.claim_id <> %s AND d.doc_type <> 'ID Proof' ORDER BY d.claim_id",
            (row["sha256"], claim_id),
        )
        documents.append(
            Document(
                row["doc_type"],
                row["original_name"],
                row["mime_type"],
                bytes(row["content"]),
                [] if row["doc_type"] == "ID Proof" else [r["claim_id"] for r in reused],
            )
        )
    return facts, documents


@router.post("/{claim_id}/review", summary="Run the automated review")
def run_review(claim_id: int, user: Manager, db: Db) -> APIResponse:
    """Advice for the claims manager. It never decides the claim."""
    claim = _find_claim(db, claim_id, user)
    if claim["status"] not in OPEN:
        raise HTTPException(status_code=409, detail="This claim has already been decided.")
    if ai.configured():
        ai_requests.check(f"review:{user.user_id}")
        ai_requests.hit(f"review:{user.user_id}")
    facts, documents = _gather(db, claim)
    review = review_claim(facts, documents)
    with transaction(db) as cursor:
        cursor.execute(
            "INSERT INTO claim_review (claim_id, risk_score, risk_level, summary, signals, readings, ai_status, "
            "created_by) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                claim_id,
                review.score,
                review.level,
                review.summary,
                json.dumps(review.signals_json()),
                json.dumps(review.readings_json()),
                review.ai_status,
                user.user_id,
            ),
        )
        cursor.execute(
            "UPDATE claim SET status = 'Under Review' WHERE claim_id = %s AND status = 'Pending'",
            (claim_id,),
        )
        audit.record(
            cursor,
            user,
            "reviewed_claim",
            "claim",
            claim_id,
            risk=review.level,
            score=review.score,
            gemini=review.ai_status,
        )
    return ok(_latest_review(db, claim_id), "Review finished")


@router.post("/{claim_id}/decision", summary="Approve or reject a claim")
def decide(claim_id: int, body: ClaimDecision, user: Manager, db: Db) -> APIResponse:
    """Approving pays the claim from the company reserve, in the same transaction."""
    with transaction(db) as cursor:
        cursor.execute("SELECT policy_id FROM claim WHERE claim_id = %s", (claim_id,))
        found = cursor.fetchone()
        if found is None:
            raise HTTPException(status_code=404, detail="Claim not found.")
        # Policy before claim, the same order as filing, so the two can't deadlock.
        cursor.execute(
            "SELECT 1 FROM policy WHERE policy_id = %s FOR UPDATE", (found["policy_id"],)
        )
        cursor.fetchone()
        cursor.execute(
            "SELECT status, claim_amount, policy_id FROM claim WHERE claim_id = %s FOR UPDATE",
            (claim_id,),
        )
        claim = cursor.fetchone()
        if claim["status"] not in OPEN:
            raise HTTPException(
                status_code=409, detail=f"This claim is already {claim['status'].lower()}."
            )
        cursor.execute(
            "SELECT risk_level FROM claim_review WHERE claim_id = %s ORDER BY review_id DESC LIMIT 1",
            (claim_id,),
        )
        review = cursor.fetchone()
        if review is None:
            raise HTTPException(status_code=409, detail="Run the review before you decide.")
        if body.status == "Approved":
            if review["risk_level"] == "HIGH" and not body.note:
                raise HTTPException(
                    status_code=400,
                    detail="This claim is high risk. Write a note saying why you're approving it.",
                )
            _pay_out(cursor, claim_id, claim)
        cursor.execute(
            "UPDATE claim SET status = %s, rejection_reason = %s, decision_note = %s, decided_by = %s, "
            "decided_at = NOW() WHERE claim_id = %s",
            (
                body.status,
                body.rejection_reason if body.status == "Rejected" else None,
                body.note,
                user.user_id,
                claim_id,
            ),
        )
        audit.record(
            cursor,
            user,
            f"{body.status.lower()}_claim",
            "claim",
            claim_id,
            amount=claim["claim_amount"],
            risk=review["risk_level"],
            **({"reason": body.rejection_reason} if body.status == "Rejected" else {}),
            **({"note": body.note} if body.note else {}),
        )
    return ok(message=f"Claim {body.status.lower()}")


def _pay_out(cursor: Any, claim_id: int, claim: dict[str, Any]) -> None:
    # Added up under the lock with a locking read, so it includes anything just committed.
    cursor.execute(
        "SELECT claim_amount FROM claim WHERE policy_id = %s AND status = 'Approved' FOR SHARE",
        (claim["policy_id"],),
    )
    used = sum(r["claim_amount"] for r in cursor.fetchall())
    cursor.execute(
        "SELECT pt.max_coverage FROM policy p JOIN policy_type pt ON pt.type_id = p.type_id WHERE p.policy_id = %s",
        (claim["policy_id"],),
    )
    left = cursor.fetchone()["max_coverage"] - used
    if claim["claim_amount"] > left:
        raise HTTPException(
            status_code=409, detail=f"This policy only has {money(left)} of cover left."
        )
    cursor.execute(
        "UPDATE company_reserve SET balance = balance - %s WHERE id = 1 AND balance >= %s",
        (claim["claim_amount"], claim["claim_amount"]),
    )
    if cursor.rowcount == 0:
        raise HTTPException(
            status_code=409, detail="The company reserve is too low to pay this claim."
        )
    cursor.execute(
        "INSERT INTO payment (policy_id, claim_id, kind, amount, payment_date, payment_mode, status) "
        "VALUES (%s, %s, 'Payout', %s, CURDATE(), 'Net Banking', 'Success')",
        (claim["policy_id"], claim_id, claim["claim_amount"]),
    )
