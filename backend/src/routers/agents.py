from decimal import Decimal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.database import fetch_all, fetch_one, transaction
from src.models.common import APIResponse, Email, ShortText, ok
from src.security import Admin, Agent, Db, temporary_password
from src.services import accounts, audit

router = APIRouter(prefix="/agents", tags=["Agents"])


class AgentCreate(BaseModel):
    name: ShortText
    email: Email
    region: ShortText
    commission_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100, decimal_places=2)


class CustomerOnboard(BaseModel):
    name: ShortText
    email: Email


@router.get("/me", summary="Your agent profile and commission")
def my_profile(user: Agent, db: Db) -> APIResponse:
    return ok(
        fetch_one(
            db,
            "SELECT a.agent_id, a.name, a.commission_rate, a.region, "
            "(SELECT COALESCE(SUM(amount), 0) FROM commission_ledger l WHERE l.agent_id = a.agent_id) "
            "AS total_commission_earned FROM agent a WHERE a.agent_id = %s",
            (user.agent_id,),
        )
    )


@router.get("/me/customers", summary="Your customers")
def my_customers(user: Agent, db: Db) -> APIResponse:
    return ok(
        fetch_all(
            db,
            "SELECT customer_id, full_name, email, kyc_status FROM customer WHERE agent_id = %s "
            "ORDER BY full_name",
            (user.agent_id,),
        )
    )


@router.post("/me/customers", status_code=201, summary="Create an account for a new customer")
def onboard_customer(body: CustomerOnboard, user: Agent, db: Db) -> APIResponse:
    """Returns a temporary password once. The customer must replace it at first sign-in."""
    password = temporary_password()
    with transaction(db) as cursor:
        customer_id = accounts.create_customer(
            cursor, name=body.name, email=body.email, agent_id=user.agent_id
        )
        accounts.create_login(
            cursor,
            email=body.email,
            password=password,
            role="customer",
            name=body.name,
            temporary=True,
            customer_id=customer_id,
        )
        audit.record(cursor, user, "onboarded_customer", "customer", customer_id)
    return ok(
        {"customer_id": customer_id, "email": body.email, "temporary_password": password},
        "Customer account created",
    )


@router.post("", status_code=201, summary="Create an agent (admin)")
def create_agent(body: AgentCreate, user: Admin, db: Db) -> APIResponse:
    password = temporary_password()
    with transaction(db) as cursor:
        cursor.execute(
            "INSERT INTO agent (name, commission_rate, region) VALUES (%s, %s, %s)",
            (body.name, body.commission_rate, body.region),
        )
        agent_id = cursor.lastrowid
        accounts.create_login(
            cursor,
            email=body.email,
            password=password,
            role="agent",
            name=body.name,
            temporary=True,
            agent_id=agent_id,
        )
        audit.record(cursor, user, "created_agent", "agent", agent_id, name=body.name)
    return ok(
        {"agent_id": agent_id, "email": body.email, "temporary_password": password}, "Agent created"
    )
