from enum import Enum

from fastapi import APIRouter, HTTPException
from mysql.connector.errors import IntegrityError
from pydantic import BaseModel

from src.database import fetch_all, transaction
from src.models.common import APIResponse, Money, ok
from src.security import Admin, Db
from src.services import audit

router = APIRouter(prefix="/policy-types", tags=["Policy Types"])


class PolicyTypeName(str, Enum):
    HEALTH = "Health"
    CAR = "Car"
    HOME = "Home"


class PolicyTypeCreate(BaseModel):
    type_name: PolicyTypeName
    base_premium: Money
    max_coverage: Money


class PolicyTypeUpdate(BaseModel):
    # The category and cover limit are fixed: changing them would alter policies already sold.
    base_premium: Money


@router.get("", summary="Insurance plans on sale")
def list_policy_types(db: Db) -> APIResponse:
    return ok(fetch_all(db, "SELECT * FROM policy_type ORDER BY type_id"))


@router.post("", status_code=201, summary="Create a plan (admin)")
def create_policy_type(body: PolicyTypeCreate, user: Admin, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        cursor.execute(
            "INSERT INTO policy_type (type_name, base_premium, max_coverage) VALUES (%s, %s, %s)",
            (body.type_name.value, body.base_premium, body.max_coverage),
        )
        type_id = cursor.lastrowid
        audit.record(
            cursor,
            user,
            "created_plan",
            "policy_type",
            type_id,
            plan=body.type_name.value,
            base_premium=body.base_premium,
            max_coverage=body.max_coverage,
        )
    return ok({"type_id": type_id}, "Plan created")


@router.put("/{type_id}", summary="Change a plan's base premium for new policies (admin)")
def update_policy_type(type_id: int, body: PolicyTypeUpdate, user: Admin, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        cursor.execute(
            "SELECT base_premium FROM policy_type WHERE type_id = %s FOR UPDATE", (type_id,)
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Plan not found.")
        cursor.execute(
            "UPDATE policy_type SET base_premium = %s WHERE type_id = %s",
            (body.base_premium, type_id),
        )
        audit.record(
            cursor,
            user,
            "changed_plan_price",
            "policy_type",
            type_id,
            old=row["base_premium"],
            new=body.base_premium,
        )
    return ok(message="Plan updated")


@router.delete("/{type_id}", summary="Delete a plan nobody has bought (admin)")
def delete_policy_type(type_id: int, user: Admin, db: Db) -> APIResponse:
    with transaction(db) as cursor:
        try:
            cursor.execute("DELETE FROM policy_type WHERE type_id = %s", (type_id,))
        except IntegrityError as e:
            raise HTTPException(
                status_code=409, detail="This plan is in use, so it can't be deleted."
            ) from e
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Plan not found.")
        audit.record(cursor, user, "deleted_plan", "policy_type", type_id)
    return ok(message="Plan deleted")
