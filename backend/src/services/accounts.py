from typing import Any

from fastapi import HTTPException
from mysql.connector.errors import IntegrityError

from src.security import hash_password


def create_login(
    cursor: Any, *, email: str, password: str, role: str, name: str, temporary: bool, **link: int
) -> int:
    """Create a login. `link` names the customer, agent or manager row it belongs to."""
    column, linked_id = next(iter(link.items()))
    if column not in {"customer_id", "agent_id", "manager_id"}:
        raise ValueError(column)
    try:
        cursor.execute(
            "INSERT INTO app_user (email, password_hash, role, display_name, must_change_password, "
            f"{column}) VALUES (%s, %s, %s, %s, %s, %s)",
            (email, hash_password(password), role, name, temporary, linked_id),
        )
    except IntegrityError as e:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from e
    return cursor.lastrowid


def create_customer(cursor: Any, *, name: str, email: str, agent_id: int) -> int:
    try:
        cursor.execute(
            "INSERT INTO customer (full_name, email, kyc_status, agent_id) VALUES (%s, %s, 'Pending', %s)",
            (name, email, agent_id),
        )
    except IntegrityError as e:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from e
    return cursor.lastrowid
