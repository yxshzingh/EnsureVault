"""Uploaded files: check them, store them, and hand them back safely."""

import hashlib
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from fastapi import HTTPException, Response, UploadFile

MAX_BYTES = 5 * 1024 * 1024
# Decided from the file's first bytes, never from its name or what the browser says.
SIGNATURES = {
    b"%PDF-": "application/pdf",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}


@dataclass(frozen=True)
class CheckedFile:
    name: str
    mime_type: str
    content: bytes
    sha256: str


def check_upload(upload: UploadFile) -> CheckedFile:
    content = upload.file.read(MAX_BYTES + 1)
    name = re.sub(
        r"[^\w .()-]", "_", (upload.filename or "file").replace("\\", "/").split("/")[-1]
    )[-200:]
    if not content:
        raise HTTPException(status_code=400, detail=f"{name} is empty.")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail=f"{name} is larger than 5 MB.")
    mime = next((m for sig, m in SIGNATURES.items() if content.startswith(sig)), None)
    if mime is None:
        raise HTTPException(status_code=415, detail=f"{name} isn't a PDF, PNG or JPEG file.")
    return CheckedFile(name, mime, content, hashlib.sha256(content).hexdigest())


def store(cursor: Any, file: CheckedFile) -> int:
    cursor.execute(
        "INSERT INTO stored_file (original_name, mime_type, size_bytes, sha256, content) "
        "VALUES (%s, %s, %s, %s, %s)",
        (file.name, file.mime_type, len(file.content), file.sha256, file.content),
    )
    return cursor.lastrowid


def as_response(row: dict[str, Any] | None) -> Response:
    """Serve a stored_file row so the browser shows it but never runs anything in it."""
    if row is None:
        raise HTTPException(status_code=404, detail="File not found.")
    return Response(
        content=bytes(row["content"]),
        media_type=row["mime_type"],
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(row['original_name'])}",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
            "Cache-Control": "private, no-store",
        },
    )
