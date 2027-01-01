from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.database import transaction
from src.models.common import APIResponse, ok
from src.security import CurrentUser, Db
from src.services.pricing import quote_premium

router = APIRouter(prefix="/premium", tags=["Premium Calculation"])


class QuoteRequest(BaseModel):
    type_id: int = Field(gt=0)
    customer_id: int | None = Field(
        None, gt=0, description="Staff only. Left out, staff get a base quote."
    )


@router.post("/calculate", summary="Quote an annual premium")
def calculate(body: QuoteRequest, user: CurrentUser, db: Db) -> APIResponse:
    customer_id = user.customer_id if user.role == "customer" else body.customer_id
    with transaction(db) as cursor:
        if user.role == "agent" and customer_id:
            cursor.execute(
                "SELECT 1 FROM customer WHERE customer_id = %s AND agent_id = %s",
                (customer_id, user.agent_id),
            )
            if cursor.fetchone() is None:
                raise HTTPException(status_code=404, detail="Customer not found.")
        # Customer 0 never exists, so it prices someone with no claims.
        return ok(quote_premium(cursor, customer_id or 0, body.type_id))
