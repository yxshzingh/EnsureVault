from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints

from src.database import fetch_all, fetch_one, transaction
from src.models.common import APIResponse, ShortText, ok
from src.security import Admin, CurrentUser, Customer, Db, ownership_filter
from src.services import audit

router = APIRouter(prefix="/policies", tags=["Policies"])


class NomineeCreate(BaseModel):
    policy_id: int = Field(gt=0)
    nominee_name: ShortText
    relation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=50)]
    share_percent: Decimal = Field(gt=0, le=100, decimal_places=2)


@router.get("", summary="Policies you can see")
def list_policies(
    user: CurrentUser,
    db: Db,
    status: Literal["Active", "Expired", "Cancelled", "Pending"] | None = None,
    type_name: Annotated[str | None, Query(max_length=20)] = None,
) -> APIResponse:
    """Customers see their own, agents see their customers', managers and admins see all."""
    scope, params = ownership_filter(user, "customer_id", "agent_id")
    if status:
        scope += " AND status = %s"
        params.append(status)
    if type_name:
        scope += " AND type_name = %s"
        params.append(type_name)
    return ok(
        fetch_all(
            db,
            f"SELECT * FROM policy_overview WHERE {scope} ORDER BY policy_id DESC LIMIT 500",
            params,
        )
    )


@router.get("/nominees", summary="Your beneficiaries")
def list_nominees(user: Customer, db: Db) -> APIResponse:
    return ok(
        fetch_all(
            db,
            "SELECT n.*, pt.type_name AS policy_type FROM nominee n JOIN policy p ON n.policy_id = p.policy_id "
            "JOIN policy_type pt ON p.type_id = pt.type_id WHERE p.customer_id = %s ORDER BY n.nom_id",
            (user.customer_id,),
        )
    )


@router.post("/nominees", status_code=201, summary="Add a beneficiary to your policy")
def add_nominee(body: NomineeCreate, user: Customer, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        # Locking the policy stops two requests at once taking the total past 100%.
        cursor.execute(
            "SELECT 1 FROM policy WHERE policy_id = %s AND customer_id = %s FOR UPDATE",
            (body.policy_id, user.customer_id),
        )
        if cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Policy not found.")
        cursor.execute(
            "SELECT COALESCE(SUM(share_percent), 0) AS total FROM nominee WHERE policy_id = %s",
            (body.policy_id,),
        )
        left = 100 - cursor.fetchone()["total"]
        if body.share_percent > left:
            raise HTTPException(
                status_code=400, detail=f"Only {left:g}% of this policy is left to share out."
            )
        cursor.execute(
            "INSERT INTO nominee (policy_id, nominee_name, relation, share_percent) VALUES (%s, %s, %s, %s)",
            (body.policy_id, body.nominee_name, body.relation, body.share_percent),
        )
        nom_id = cursor.lastrowid
        audit.record(
            cursor,
            user,
            "added_beneficiary",
            "policy",
            body.policy_id,
            name=body.nominee_name,
            share=body.share_percent,
        )
    return ok({"nom_id": nom_id, **body.model_dump()}, "Beneficiary added")


@router.delete("/nominees/{nom_id}", summary="Remove a beneficiary from your policy")
def delete_nominee(nom_id: int, user: Customer, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        cursor.execute(
            "SELECT n.policy_id, n.nominee_name FROM nominee n JOIN policy p ON p.policy_id = n.policy_id "
            "WHERE n.nom_id = %s AND p.customer_id = %s",
            (nom_id, user.customer_id),
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Beneficiary not found.")
        cursor.execute("DELETE FROM nominee WHERE nom_id = %s", (nom_id,))
        audit.record(
            cursor,
            user,
            "removed_beneficiary",
            "policy",
            row["policy_id"],
            name=row["nominee_name"],
        )
    return ok(message="Beneficiary removed")


@router.get("/{policy_id}", summary="A policy with its beneficiaries and payments")
def get_policy(policy_id: int, user: CurrentUser, db: Db) -> APIResponse:
    scope, params = ownership_filter(user, "o.customer_id", "o.agent_id")
    policy: Any = fetch_one(
        db,
        "SELECT o.*, u.email AS agent_email FROM policy_overview o "
        f"LEFT JOIN app_user u ON u.agent_id = o.agent_id WHERE o.policy_id = %s AND {scope}",
        [policy_id, *params],
    )
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found.")
    policy["nominees"] = fetch_all(
        db, "SELECT * FROM nominee WHERE policy_id = %s ORDER BY nom_id", (policy_id,)
    )
    policy["payments"] = fetch_all(
        db,
        "SELECT txn_id, kind, amount, payment_date, payment_mode, status, card_last4, failure_reason, claim_id "
        "FROM payment WHERE policy_id = %s ORDER BY txn_id DESC",
        (policy_id,),
    )
    return ok(policy)


@router.post("/{policy_id}/cancel", summary="Cancel a policy (admin)")
def cancel_policy(policy_id: int, user: Admin, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        cursor.execute(
            "UPDATE policy SET status = 'Cancelled' WHERE policy_id = %s "
            "AND status IN ('Active', 'Pending') AND end_date >= CURDATE()",
            (policy_id,),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=409, detail="Only a current policy can be cancelled.")
        audit.record(cursor, user, "cancelled_policy", "policy", policy_id)
    return ok(message="Policy cancelled")
