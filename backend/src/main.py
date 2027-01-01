import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.config import settings
from src.database import close_pool, init_pool
from src.routers import (
    admin,
    agents,
    ai,
    auth,
    claims,
    kyc,
    payments,
    policies,
    policy_requests,
    policy_types,
    premium,
)

logger = logging.getLogger("ensurevault")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage startup and shutdown of the application."""
    init_pool()
    yield
    close_pool()


app = FastAPI(
    title="EnsureVault API",
    description="Insurance policies, payments and claims, with an automated review for every claim.",
    version="1.0.0",
    lifespan=lifespan,
)

# No CORS: the website passes /api requests through its own address, so browsers
# never need to call this server from another site.


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Say what's wrong in one sentence, without repeating what was sent (it may be a password)."""
    first = exc.errors()[0]
    where = str(first["loc"][-1]).replace("_", " ") if first.get("loc") else "request"
    message = first["msg"].removeprefix("Value error, ")
    detail = (
        message
        if first["type"] == "value_error"
        else f"{where.capitalize()}: {message[0].lower()}{message[1:]}."
    )
    return JSONResponse(status_code=422, content={"detail": detail})


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Log the details, and never send database errors to the browser."""
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500, content={"detail": "Something went wrong. Please try again."}
    )


@app.get("/", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "EnsureVault API", "version": app.version}


for module in (
    admin,
    agents,
    ai,
    auth,
    claims,
    kyc,
    payments,
    policy_requests,  # before policies: see the note in that file
    policies,
    policy_types,
    premium,
):
    app.include_router(module.router, prefix=settings.API_V1_PREFIX)
