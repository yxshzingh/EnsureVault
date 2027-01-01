from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, model_validator

from src.database import fetch_all, fetch_one, transaction
from src.models.common import APIResponse, Reason, ok
from src.security import CurrentUser, Customer, Db, ownership_filter
from src.services import audit, files

router = APIRouter(prefix="/kyc", tags=["Identity Verification"])

IdType = Literal["Aadhaar", "PAN", "Passport", "Voter ID", "Driving Licence"]


class KycDecision(BaseModel):
    status: Literal["Verified", "Rejected"]
    rejection_reason: Reason | None = None

    @model_validator(mode="after")
    def _reason_needed(self):
        if self.status == "Rejected" and not self.rejection_reason:
            raise ValueError("Give a reason when rejecting a document.")
        return self


@router.post("", status_code=201, summary="Send an identity document for checking")
def submit(
    user: Customer, db: Db, id_type: Annotated[IdType, Form()], file: Annotated[UploadFile, File()]
) -> APIResponse:
    checked = files.check_upload(file)
    with transaction(db) as cursor:
        cursor.execute(
            "SELECT kyc_status FROM customer WHERE customer_id = %s FOR UPDATE", (user.customer_id,)
        )
        if cursor.fetchone()["kyc_status"] == "Verified":
            raise HTTPException(status_code=409, detail="Your identity is already verified.")
        cursor.execute(
            "SELECT 1 FROM kyc_submission WHERE customer_id = %s AND status = 'Pending'",
            (user.customer_id,),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Your document is already being checked.")
        cursor.execute(
            "INSERT INTO kyc_submission (customer_id, id_type, file_id) VALUES (%s, %s, %s)",
            (user.customer_id, id_type, files.store(cursor, checked)),
        )
        submission_id = cursor.lastrowid
        cursor.execute(
            "UPDATE customer SET kyc_status = 'Pending' WHERE customer_id = %s", (user.customer_id,)
        )
        audit.record(cursor, user, "submitted_identity", "kyc", submission_id, id_type=id_type)
    return ok({"submission_id": submission_id}, "Document sent for checking")


@router.get("/me", summary="Your verification status")
def my_status(user: Customer, db: Db) -> APIResponse:
    customer = fetch_one(
        db, "SELECT kyc_status FROM customer WHERE customer_id = %s", (user.customer_id,)
    )
    latest = fetch_one(
        db,
        "SELECT submission_id, id_type, status, submitted_at, reviewed_at, rejection_reason "
        "FROM kyc_submission WHERE customer_id = %s ORDER BY submission_id DESC LIMIT 1",
        (user.customer_id,),
    )
    return ok({"kyc_status": customer["kyc_status"], "latest": latest})


@router.get("/pending", summary="Identity documents waiting for you to check")
def pending(user: CurrentUser, db: Db) -> APIResponse:
    _staff_only(user)
    scope, params = ownership_filter(user, "c.customer_id", "c.agent_id")
    return ok(
        fetch_all(
            db,
            "SELECT k.submission_id, k.customer_id, c.full_name AS customer_name, c.email, k.id_type, "
            "k.submitted_at, f.original_name, f.mime_type FROM kyc_submission k "
            "JOIN customer c ON c.customer_id = k.customer_id JOIN stored_file f ON f.file_id = k.file_id "
            f"WHERE k.status = 'Pending' AND {scope} ORDER BY k.submitted_at",
            params,
        )
    )


@router.get("/{submission_id}/file", summary="Open an identity document")
def open_file(submission_id: int, user: CurrentUser, db: Db) -> Response:
    if user.role == "claims_manager":
        raise HTTPException(status_code=403, detail="Your account can't do this.")
    scope, params = ownership_filter(user, "c.customer_id", "c.agent_id")
    return files.as_response(
        fetch_one(
            db,
            "SELECT f.* FROM kyc_submission k JOIN customer c ON c.customer_id = k.customer_id "
            f"JOIN stored_file f ON f.file_id = k.file_id WHERE k.submission_id = %s AND {scope}",
            [submission_id, *params],
        )
    )


@router.post("/{submission_id}/decision", summary="Verify or reject an identity document")
def decide(submission_id: int, body: KycDecision, user: CurrentUser, db: Db) -> APIResponse:
    _staff_only(user)
    scope, params = ownership_filter(user, "c.customer_id", "c.agent_id")
    with transaction(db) as cursor:
        cursor.execute(
            "SELECT k.customer_id, k.status FROM kyc_submission k "
            f"JOIN customer c ON c.customer_id = k.customer_id WHERE k.submission_id = %s AND {scope} FOR UPDATE",
            [submission_id, *params],
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Submission not found.")
        if row["status"] != "Pending":
            raise HTTPException(status_code=409, detail="This document has already been checked.")
        reason = body.rejection_reason if body.status == "Rejected" else None
        cursor.execute(
            "UPDATE kyc_submission SET status = %s, reviewed_by = %s, reviewed_at = NOW(), "
            "rejection_reason = %s WHERE submission_id = %s",
            (body.status, user.user_id, reason, submission_id),
        )
        cursor.execute(
            "UPDATE customer SET kyc_status = %s WHERE customer_id = %s",
            (body.status, row["customer_id"]),
        )
        audit.record(
            cursor,
            user,
            f"identity_{body.status.lower()}",
            "kyc",
            submission_id,
            customer_id=row["customer_id"],
            **({"reason": reason} if reason else {}),
        )
    return ok(message=f"Identity {body.status.lower()}")


def _staff_only(user: CurrentUser) -> None:
    if user.role not in ("agent", "admin"):
        raise HTTPException(status_code=403, detail="Your account can't do this.")
