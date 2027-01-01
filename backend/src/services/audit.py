import json
from typing import Any

from src.security import User


def record(
    cursor: Any, user: User, action: str, entity: str, entity_id: int | None, **detail: Any
) -> None:
    """Write an audit entry in the caller's transaction, so both are saved or neither is."""
    cursor.execute(
        "INSERT INTO audit_log (user_id, actor_name, actor_role, action, entity, entity_id, detail) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (
            user.user_id,
            user.name,
            user.role,
            action,
            entity,
            entity_id,
            json.dumps(detail, default=str) if detail else None,
        ),
    )
