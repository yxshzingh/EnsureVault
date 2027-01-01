from datetime import date, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from src.database import fetch_all, transaction
from src.models.common import APIResponse, ok
from src.security import CurrentUser, Customer, Db, ownership_filter
from src.services import audit, gateway

router = APIRouter(prefix="/payments", tags=["Payments"])

PAY_EARLY_DAYS = 30


class PremiumPayment(BaseModel):
    policy_id: int = Field(gt=0)
    card_number: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[\d ]{12,23}$")]
    payment_mode: Literal["Credit Card", "Debit Card"] = "Credit Card"
    # Made once per attempt by the browser, so a double click or retry can't charge twice.
    idempotency_key: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{16,64}$")]


def _result(row: dict[str, Any]) -> APIResponse:
    if row["status"] != "Success":
        raise HTTPException(status_code=402, detail=row["failure_reason"])
    return ok(
        {"txn_id": row["txn_id"], "policy_id": row["policy_id"], "amount": row["amount"]},
        "Payment received",
    )


@router.post("/premium", summary="Pay the next premium (test mode)")
def pay_premium(body: PremiumPayment, user: Customer, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        # The lock makes two payments for one policy take turns.
        cursor.execute(
            "SELECT policy_id FROM policy WHERE policy_id = %s AND customer_id = %s FOR UPDATE",
            (body.policy_id, user.customer_id),
        )
        if cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Policy not found.")
        cursor.execute(
            "SELECT txn_id, policy_id, amount, status, failure_reason FROM payment WHERE idempotency_key = %s",
            (body.idempotency_key,),
        )
        earlier = cursor.fetchone()
        if earlier:
            if earlier["policy_id"] != body.policy_id:
                raise HTTPException(
                    status_code=409, detail="This payment reference has been used already."
                )
            row = earlier
        else:
            row = _charge(cursor, body, user)
    return _result(row)


def _charge(cursor: Any, body: PremiumPayment, user: Customer) -> dict[str, Any]:
    cursor.execute(
        "SELECT status, premium_amount, next_due_date, CURDATE() AS today FROM policy_overview "
        "WHERE policy_id = %s",
        (body.policy_id,),
    )
    policy = cursor.fetchone()
    if policy["status"] not in ("Active", "Pending"):
        raise HTTPException(status_code=409, detail=f"This policy is {policy['status'].lower()}.")
    due: date | None = policy["next_due_date"]
    if due is None:
        raise HTTPException(status_code=409, detail="This policy is fully paid.")
    if policy["status"] == "Active" and due > policy["today"] + timedelta(days=PAY_EARLY_DAYS):
        raise HTTPException(
            status_code=409, detail=f"The next premium isn't due until {due:%d %b %Y}."
        )
    try:
        charge = gateway.charge(body.card_number)
    except gateway.NotATestCard as e:
        raise HTTPException(
            status_code=400,
            detail="Payments are in test mode. Use one of the test cards, never a real one.",
        ) from e

    status = "Success" if charge.succeeded else "Failed"
    cursor.execute(
        "INSERT INTO payment (policy_id, kind, amount, payment_date, payment_mode, status, card_last4, "
        "failure_reason, idempotency_key) VALUES (%s, 'Premium', %s, CURDATE(), %s, %s, %s, %s, %s)",
        (
            body.policy_id,
            policy["premium_amount"],
            body.payment_mode,
            status,
            charge.last4,
            charge.failure_reason,
            body.idempotency_key,
        ),
    )
    txn_id = cursor.lastrowid
    if charge.succeeded:
        cursor.execute(
            "UPDATE policy SET status = 'Active' WHERE policy_id = %s", (body.policy_id,)
        )
    audit.record(
        cursor,
        user,
        "paid_premium" if charge.succeeded else "payment_failed",
        "policy",
        body.policy_id,
        txn_id=txn_id,
        amount=policy["premium_amount"],
    )
    return {
        "txn_id": txn_id,
        "policy_id": body.policy_id,
        "amount": policy["premium_amount"],
        "status": status,
        "failure_reason": charge.failure_reason,
    }


@router.get("", summary="Payments you can see, newest first")
def list_payments(user: CurrentUser, db: Db) -> APIResponse:
    scope, params = ownership_filter(user, "p.customer_id", "p.agent_id")
    return ok(
        fetch_all(
            db,
            "SELECT pay.txn_id, pay.policy_id, pay.claim_id, pay.kind, pay.amount, pay.payment_date, "
            "pay.payment_mode, pay.status, pay.card_last4, pay.failure_reason, pt.type_name "
            "FROM payment pay JOIN policy p ON p.policy_id = pay.policy_id "
            f"JOIN policy_type pt ON pt.type_id = p.type_id WHERE {scope} ORDER BY pay.txn_id DESC LIMIT 200",
            params,
        )
    )
