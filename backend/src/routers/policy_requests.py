from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.database import fetch_all, transaction
from src.models.common import APIResponse, Reason, ok
from src.security import Agent, CurrentUser, Customer, Db, User, ownership_filter
from src.services import audit
from src.services.pricing import quote_premium

# Registered before the policies router, so "/policies/requests" is not read as a policy ID.
router = APIRouter(prefix="/policies/requests", tags=["Policy Requests"])


class PolicyRequestCreate(BaseModel):
    type_id: int = Field(gt=0)
    start_date: date
    term_years: int = Field(1, ge=1, le=5)


class RejectRequest(BaseModel):
    rejection_reason: Reason


@router.post("", status_code=201, summary="Ask for a policy")
def request_policy(body: PolicyRequestCreate, user: Customer, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        cursor.execute(
            "SELECT kyc_status, %s < CURDATE() AS in_past, "
            "%s > DATE_ADD(CURDATE(), INTERVAL 1 YEAR) AS too_far FROM customer WHERE customer_id = %s FOR UPDATE",
            (body.start_date, body.start_date, user.customer_id),
        )
        customer = cursor.fetchone()
        if customer["kyc_status"] != "Verified":
            raise HTTPException(
                status_code=409, detail="Verify your identity before asking for a policy."
            )
        if customer["in_past"]:
            raise HTTPException(status_code=400, detail="Cover can't start in the past.")
        if customer["too_far"]:
            raise HTTPException(status_code=400, detail="Cover must start within the next year.")
        cursor.execute(
            "SELECT 1 FROM policy_request WHERE customer_id = %s AND type_id = %s AND status = 'Pending'",
            (user.customer_id, body.type_id),
        )
        if cursor.fetchone():
            raise HTTPException(
                status_code=409, detail="You already have a request waiting for this plan."
            )
        quote = quote_premium(cursor, user.customer_id, body.type_id)
        cursor.execute(
            # A trigger replaces agent_id 0 with the customer's own agent.
            "INSERT INTO policy_request (customer_id, agent_id, type_id, start_date, end_date, premium_amount) "
            "VALUES (%s, 0, %s, %s, DATE_ADD(%s, INTERVAL %s YEAR), %s)",
            (
                user.customer_id,
                body.type_id,
                body.start_date,
                body.start_date,
                body.term_years,
                quote["calculated_premium"],
            ),
        )
        request_id = cursor.lastrowid
        cursor.execute(
            "INSERT INTO policy_request_log (request_id, action) VALUES (%s, 'Created')",
            (request_id,),
        )
        audit.record(
            cursor, user, "requested_policy", "policy_request", request_id, plan=quote["type_name"]
        )
    return ok(
        {
            "request_id": request_id,
            "status": "Pending",
            "premium_amount": quote["calculated_premium"],
        },
        "Request sent to your agent",
    )


@router.get("", summary="Policy requests you can see")
def list_requests(
    user: CurrentUser, db: Db, status: Literal["Pending", "Approved", "Rejected"] | None = None
) -> APIResponse:
    if user.role == "claims_manager":
        raise HTTPException(status_code=403, detail="Your account can't do this.")
    scope, params = ownership_filter(user, "pr.customer_id", "pr.agent_id")
    if status:
        scope += " AND pr.status = %s"
        params.append(status)
    return ok(
        fetch_all(
            db,
            "SELECT pr.*, c.full_name AS customer_name, c.email AS customer_email, pt.type_name "
            "FROM policy_request pr JOIN customer c ON pr.customer_id = c.customer_id "
            "JOIN policy_type pt ON pr.type_id = pt.type_id "
            f"WHERE {scope} ORDER BY pr.request_id DESC LIMIT 200",
            params,
        )
    )


def _lock_pending(cursor: Any, request_id: int, user: User) -> None:
    cursor.execute(
        "SELECT status FROM policy_request WHERE request_id = %s AND agent_id = %s FOR UPDATE",
        (request_id, user.agent_id),
    )
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Request not found.")
    if row["status"] != "Pending":
        raise HTTPException(status_code=409, detail="This request has already been handled.")


@router.post("/{request_id}/approve", summary="Approve your customer's request")
def approve(request_id: int, user: Agent, db: Db) -> APIResponse:
    """Creates the policy. Cover begins once the first premium is paid."""
    with transaction(db) as cursor:
        _lock_pending(cursor, request_id, user)
        cursor.callproc("approve_policy_request", (request_id, user.agent_id))
        policy_id = next(iter(cursor.stored_results())).fetchone()["created_policy_id"]
        audit.record(
            cursor, user, "approved_request", "policy_request", request_id, policy_id=policy_id
        )
    return ok({"request_id": request_id, "policy_id": policy_id}, "Request approved")


@router.post("/{request_id}/reject", summary="Reject your customer's request")
def reject(request_id: int, body: RejectRequest, user: Agent, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        _lock_pending(cursor, request_id, user)
        cursor.callproc("reject_policy_request", (request_id, user.agent_id, body.rejection_reason))
        audit.record(
            cursor,
            user,
            "rejected_request",
            "policy_request",
            request_id,
            reason=body.rejection_reason,
        )
    return ok(message="Request rejected")
