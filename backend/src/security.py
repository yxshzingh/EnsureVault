"""Passwords, login sessions and permission checks."""

import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, Response
from mysql.connector.pooling import PooledMySQLConnection

from src.config import settings
from src.database import fetch_one, get_db

COOKIE_NAME = "ev_session"
ALGORITHM = "HS256"

_hasher = PasswordHasher()
# Checked when an email is unknown, so a wrong email takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))

Db = Annotated[PooledMySQLConnection, Depends(get_db)]


@dataclass(frozen=True)
class User:
    user_id: int
    email: str
    role: str
    name: str
    customer_id: int | None
    agent_id: int | None
    must_change_password: bool
    session_version: int


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def temporary_password() -> str:
    return secrets.token_urlsafe(9)


def start_session(response: Response, user_id: int, session_version: int) -> None:
    expires = datetime.now(UTC) + timedelta(hours=settings.SESSION_HOURS)
    token = jwt.encode(
        {"sub": str(user_id), "ver": session_version, "exp": expires},
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.SESSION_HOURS * 3600,
        httponly=True,  # page scripts cannot read it
        secure=settings.COOKIE_SECURE,
        samesite="lax",  # other sites cannot send it with their own form posts
        path="/",
    )


def end_session(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def get_session_user(request: Request, db: Db) -> User:
    """The signed-in user, including one who still has to change a temporary password."""
    signed_out = HTTPException(status_code=401, detail="Please sign in.")
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise signed_out
    try:
        claims = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]}
        )
        user_id, version = int(claims["sub"]), int(claims["ver"])
    except (jwt.PyJWTError, KeyError, ValueError) as e:
        raise signed_out from e
    row = fetch_one(
        db,
        "SELECT user_id, email, role, display_name AS name, customer_id, agent_id, "
        "must_change_password, session_version FROM app_user WHERE user_id = %s",
        (user_id,),
    )
    if row is None or row["session_version"] != version:
        raise signed_out
    return User(**{**row, "must_change_password": bool(row["must_change_password"])})


def get_current_user(user: Annotated[User, Depends(get_session_user)]) -> User:
    if user.must_change_password:
        raise HTTPException(status_code=403, detail="Please change your temporary password first.")
    return user


def require(*roles: str):
    """Dependency that only lets the given roles through."""

    def check(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Your account can't do this.")
        return user

    return check


CurrentUser = Annotated[User, Depends(get_current_user)]
Customer = Annotated[User, Depends(require("customer"))]
Agent = Annotated[User, Depends(require("agent"))]
Manager = Annotated[User, Depends(require("claims_manager"))]
Admin = Annotated[User, Depends(require("admin"))]


def ownership_filter(user: User, customer_col: str, agent_col: str) -> tuple[str, list[int]]:
    """SQL condition limiting rows to what this user may see."""
    if user.role == "customer":
        return f"{customer_col} = %s", [user.customer_id]
    if user.role == "agent":
        return f"{agent_col} = %s", [user.agent_id]
    return "1=1", []


class RateLimiter:
    """Small in-memory limiter. Counts per server process, which suits one instance."""

    def __init__(self, limit: int, window_seconds: int, message: str):
        self.limit, self.window, self.message = limit, window_seconds, message
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _recent(self, key: str) -> deque[float]:
        hits, cutoff = self._hits[key], time.monotonic() - self.window
        while hits and hits[0] < cutoff:
            hits.popleft()
        return hits

    def check(self, key: str) -> None:
        with self._lock:
            if len(self._recent(key)) >= self.limit:
                raise HTTPException(status_code=429, detail=self.message)

    def hit(self, key: str) -> None:
        with self._lock:
            if len(self._hits) > 10_000:
                for stale in [k for k in self._hits if not self._recent(k)]:
                    del self._hits[stale]
            self._recent(key).append(time.monotonic())

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


login_failures = RateLimiter(
    8, 300, "Too many failed sign-ins. Please wait 5 minutes and try again."
)
ai_requests = RateLimiter(20, 3600, "You've reached the hourly limit for AI requests.")
