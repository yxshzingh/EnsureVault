from decimal import Decimal
from typing import Any

from fastapi import HTTPException


def quote_premium(cursor: Any, customer_id: int, type_id: int) -> dict[str, Any]:
    """Annual premium worked out by the calculate_premium procedure. Never taken from the client."""
    cursor.execute("SELECT 1 FROM policy_type WHERE type_id = %s", (type_id,))
    if cursor.fetchone() is None:
        raise HTTPException(status_code=404, detail="Plan not found.")
    cursor.callproc("calculate_premium", (customer_id, type_id))
    for result in cursor.stored_results():
        return result.fetchone()
    raise RuntimeError("calculate_premium returned nothing")


def money(value: Decimal) -> str:
    """Format as rupees with Indian digit grouping, such as ₹1,25,000."""
    whole, _, paise = f"{value:.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    grouped = f"{head},{tail}" if head else tail
    return f"₹{grouped}" + (f".{paise}" if paise != "00" else "")
