from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=150,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
Money = Annotated[Decimal, Field(gt=0, le=100_000_000, decimal_places=2)]


class APIResponse(BaseModel):
    """Standard envelope returned by every endpoint."""

    success: bool = Field(True, description="Whether the request completed successfully")
    message: str = Field(..., description="Human-readable status message")
    data: Any | None = Field(None, description="Payload; its shape varies per endpoint")


def _plain(value: Any) -> Any:
    """Send money as JSON numbers everywhere, rather than strings in some places."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def ok(data: Any = None, message: str = "OK") -> APIResponse:
    return APIResponse(message=message, data=_plain(data))
