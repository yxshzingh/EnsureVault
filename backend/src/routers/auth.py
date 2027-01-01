from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from src.database import fetch_one, transaction
from src.models.common import APIResponse, Email, ShortText, ok
from src.security import (
    Db,
    User,
    end_session,
    get_session_user,
    hash_password,
    login_failures,
    start_session,
    verify_password,
)
from src.services import accounts, audit

router = APIRouter(prefix="/auth", tags=["Authentication"])

Password = Annotated[str, Field(min_length=8, max_length=128)]


class RegisterRequest(BaseModel):
    name: ShortText
    email: Email
    password: Password


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: Password


def _profile(db: Db, user: User) -> dict:
    profile = {
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "customer_id": user.customer_id,
        "agent_id": user.agent_id,
        "must_change_password": user.must_change_password,
    }
    if user.customer_id:
        row = fetch_one(
            db, "SELECT kyc_status FROM customer WHERE customer_id = %s", (user.customer_id,)
        )
        profile["kyc_status"] = row["kyc_status"] if row else None
    return profile


@router.post("/login", summary="Sign in with email and password")
def login(body: LoginRequest, response: Response, db: Db) -> APIResponse:
    login_failures.check(body.email)
    row = fetch_one(
        db,
        "SELECT user_id, email, role, display_name AS name, customer_id, agent_id, "
        "must_change_password, session_version, password_hash FROM app_user WHERE email = %s",
        (body.email,),
    )
    if not verify_password(body.password, row["password_hash"] if row else None) or row is None:
        login_failures.hit(body.email)
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    login_failures.clear(body.email)
    row.pop("password_hash")
    user = User(**{**row, "must_change_password": bool(row["must_change_password"])})
    with transaction(db) as cursor:
        audit.record(cursor, user, "signed_in", "user", user.user_id)
    start_session(response, user.user_id, user.session_version)
    return ok(_profile(db, user), "Signed in")


@router.post("/logout", summary="Sign out")
def logout(response: Response) -> APIResponse:
    end_session(response)
    return ok(message="Signed out")


@router.get("/me", summary="The signed-in user")
def me(user: Annotated[User, Depends(get_session_user)], db: Db) -> APIResponse:
    return ok(_profile(db, user))


@router.post("/register", status_code=201, summary="Create a customer account")
def register(body: RegisterRequest, db: Db) -> APIResponse:
    if body.email.endswith("@ensurevault.com"):
        raise HTTPException(
            status_code=400, detail="Staff accounts are created by an administrator."
        )
    with transaction(db) as cursor:
        # Share new customers out: pick the agent who has the fewest.
        cursor.execute(
            "SELECT a.agent_id FROM agent a LEFT JOIN customer c ON c.agent_id = a.agent_id "
            "GROUP BY a.agent_id ORDER BY COUNT(c.customer_id), a.agent_id LIMIT 1"
        )
        agent = cursor.fetchone()
        if agent is None:
            raise HTTPException(status_code=503, detail="No agents are available yet.")
        customer_id = accounts.create_customer(
            cursor, name=body.name, email=body.email, agent_id=agent["agent_id"]
        )
        accounts.create_login(
            cursor,
            email=body.email,
            password=body.password,
            role="customer",
            name=body.name,
            temporary=False,
            customer_id=customer_id,
        )
    return ok(message="Account created")


@router.post("/change-password", summary="Change your password and sign out other devices")
def change_password(
    body: ChangePasswordRequest,
    response: Response,
    user: Annotated[User, Depends(get_session_user)],
    db: Db,
) -> APIResponse:
    login_failures.check(user.email)
    row = fetch_one(db, "SELECT password_hash FROM app_user WHERE user_id = %s", (user.user_id,))
    if row is None or not verify_password(body.current_password, row["password_hash"]):
        login_failures.hit(user.email)
        raise HTTPException(status_code=400, detail="Your current password is wrong.")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="Choose a password you haven't just used.")
    with transaction(db) as cursor:
        cursor.execute(
            "UPDATE app_user SET password_hash = %s, must_change_password = FALSE, "
            "session_version = session_version + 1 WHERE user_id = %s",
            (hash_password(body.new_password), user.user_id),
        )
        audit.record(cursor, user, "changed_password", "user", user.user_id)
    start_session(response, user.user_id, user.session_version + 1)
    return ok(message="Password changed")
