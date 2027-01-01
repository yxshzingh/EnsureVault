import json

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.database import fetch_all, fetch_one, transaction
from src.models.common import APIResponse, Email, ShortText, ok
from src.security import Admin, Db, temporary_password
from src.services import accounts, audit

router = APIRouter(prefix="/admin", tags=["Admin"])


class ClaimsManagerCreate(BaseModel):
    name: ShortText
    email: Email
    region: ShortText
    specialization: ShortText


@router.get("/dashboard", summary="Company figures and the agent leaderboard")
def dashboard(user: Admin, db: Db) -> APIResponse:
    kpis = fetch_one(
        db,
        """
        SELECT
            (SELECT COALESCE(SUM(amount), 0) FROM payment
              WHERE kind = 'Premium' AND status = 'Success') AS total_revenue,
            (SELECT COALESCE(SUM(amount), 0) FROM payment
              WHERE kind = 'Payout' AND status = 'Success') AS total_payouts,
            (SELECT COUNT(*) FROM policy_overview WHERE status = 'Active') AS active_policies,
            (SELECT COUNT(*) FROM claim WHERE status = 'Approved') AS approved_claims_count,
            (SELECT COUNT(*) FROM claim WHERE status = 'Rejected') AS rejected_claims_count,
            (SELECT COUNT(*) FROM claim WHERE status IN ('Pending', 'Under Review')) AS open_claims_count,
            (SELECT COALESCE(MAX(balance), 0) FROM company_reserve WHERE id = 1) AS reserve_balance
        """,
    )
    return ok(
        {"kpis": kpis, "leaderboard": fetch_all(db, "SELECT * FROM v_agent_leaderboard LIMIT 10")}
    )


@router.post("/claims-managers", status_code=201, summary="Create a claims manager")
def create_claims_manager(body: ClaimsManagerCreate, user: Admin, db: Db) -> APIResponse:
    password = temporary_password()
    with transaction(db) as cursor:
        cursor.execute(
            "INSERT INTO claims_manager (name, region, specialization) VALUES (%s, %s, %s)",
            (body.name, body.region, body.specialization),
        )
        manager_id = cursor.lastrowid
        accounts.create_login(
            cursor,
            email=body.email,
            password=password,
            role="claims_manager",
            name=body.name,
            temporary=True,
            manager_id=manager_id,
        )
        audit.record(
            cursor, user, "created_claims_manager", "claims_manager", manager_id, name=body.name
        )
    return ok(
        {"manager_id": manager_id, "email": body.email, "temporary_password": password},
        "Claims manager created",
    )


@router.get("/audit-log", summary="Who did what, newest first")
def audit_log(
    user: Admin,
    db: Db,
    entity: str | None = Query(None, max_length=30),
    before: int | None = Query(None, gt=0, description="Only entries older than this audit_id"),
    limit: int = Query(50, ge=1, le=200),
) -> APIResponse:
    where, params = ["1=1"], []
    if entity:
        where.append("entity = %s")
        params.append(entity)
    if before:
        where.append("audit_id < %s")
        params.append(before)
    rows = fetch_all(
        db,
        f"SELECT * FROM audit_log WHERE {' AND '.join(where)} ORDER BY audit_id DESC LIMIT %s",
        [*params, limit],
    )
    for row in rows:
        row["detail"] = json.loads(row["detail"]) if row["detail"] else {}
    return ok(rows)
