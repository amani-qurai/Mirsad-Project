"""The FastAPI application.

``/health`` is the liveness probe Docker Compose and CI use. The upload routes are in
``app/api/uploads.py``. Errors leave as a code and its context, never a sentence (NN-6).
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.aggregates import router as aggregates_router
from app.api.auth import router as auth_router
from app.api.closures import router as closures_router
from app.api.queue import router as queue_router
from app.api.reports import router as reports_router
from app.api.uploads import read_in_background, router
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.repositories import uploads as repo

log = logging.getLogger(__name__)

STATUS = {
    ErrorCode.UPLOAD_TOO_LARGE: 413,
    ErrorCode.AUTH_REQUIRED: 401,
    ErrorCode.AUTH_INVALID: 401,
    ErrorCode.AUTH_FORBIDDEN: 403,
    ErrorCode.AUTH_TOO_MANY_ATTEMPTS: 429,
    ErrorCode.UPLOAD_NOT_FOUND: 404,
    ErrorCode.WEEK_NOT_FOUND: 404,
    ErrorCode.RANGE_INVALID: 400,
    ErrorCode.CLOSURE_NOT_FOUND: 404,
    ErrorCode.CLOSURE_ALREADY_WITHDRAWN: 409,
    ErrorCode.PRODUCT_NOT_FOUND: 404,
    ErrorCode.RESOLUTION_NOT_FOUND: 404,
    ErrorCode.QUESTION_NOT_OPEN: 409,
    ErrorCode.VAT_QUESTION_NOT_OPEN: 409,
    ErrorCode.DATE_FORMAT_QUESTION_NOT_OPEN: 409,
    ErrorCode.BRANCH_NOT_FOUND: 404,
    ErrorCode.RESOLUTION_ALREADY_REVERSED: 409,
}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # A file stored before a restart, and not yet read, is read now: none is left waiting.
    if os.environ.get("DATABASE_URL"):
        with engine().connect() as conn:
            pending = repo.waiting(conn)
        for upload_id in pending:
            asyncio.get_running_loop().run_in_executor(None, _resume, upload_id)
    yield


def _resume(upload_id: int) -> None:
    try:
        read_in_background(upload_id)
    except Exception:  # already logged and marked failed by the job
        log.warning("upload %s left as failed", upload_id)


app = FastAPI(title="Mirsad API", version="0.1.0", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(router)
app.include_router(queue_router)
app.include_router(reports_router)
app.include_router(aggregates_router)
app.include_router(closures_router)


@app.exception_handler(MirsadError)
async def mirsad_error(_: Request, error: MirsadError) -> JSONResponse:
    return JSONResponse(error.to_dict(), status_code=STATUS.get(error.code, 422))


@app.exception_handler(Exception)
async def unexpected(_: Request, error: Exception) -> JSONResponse:
    # A failure we did not foresee still leaves as a code, never Starlette's English text
    # (NN-6, Imam's review of #16). Logged in full here; nothing of it reaches the client.
    log.exception("unexpected error", exc_info=error)
    return JSONResponse(MirsadError(ErrorCode.INTERNAL_ERROR, {}).to_dict(), status_code=500)


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    # FastAPI's own validation message is an English sentence; the client gets a code and
    # the names of the fields instead (NN-6).
    fields = sorted({".".join(str(p) for p in e["loc"] if p != "body") for e in error.errors()})
    return JSONResponse(MirsadError(ErrorCode.REQUEST_INVALID, {"fields": ", ".join(fields)}).to_dict(), status_code=422)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
