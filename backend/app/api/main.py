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
from fastapi.responses import JSONResponse

from app.api.uploads import read_in_background, router
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.repositories import uploads as repo

log = logging.getLogger(__name__)

STATUS = {
    ErrorCode.UPLOAD_TOO_LARGE: 413,
    ErrorCode.UPLOAD_NOT_FOUND: 404,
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
app.include_router(router)


@app.exception_handler(MirsadError)
async def mirsad_error(_: Request, error: MirsadError) -> JSONResponse:
    return JSONResponse(error.to_dict(), status_code=STATUS.get(error.code, 422))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
