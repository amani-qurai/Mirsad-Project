"""Upload endpoints (M-008, D-026). HTTP only: storing and reading live elsewhere.

POST /uploads stores the file at once and answers 202; the file is read in the background
(ADR-0001 §4.8). GET /uploads/{id} shows where it is and what it said. Errors are codes
with context (NN-6); the interface words them.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, File, Form, UploadFile

from app.api.auth import Reader, Resolver
from app.config import UPLOAD_MAX_BYTES
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.pipeline.filenames import parse_file_name
from app.pipeline.ingest import process_upload
from app.repositories import uploads as repo

router = APIRouter()


def read_in_background(upload_id: int) -> None:
    process_upload(engine(), upload_id)


@router.get("/branches")
def list_branches(_: Reader) -> list[dict[str, Any]]:
    with engine().connect() as conn:
        return repo.branches(conn)


@router.post("/uploads", status_code=202)
async def upload(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    user: Resolver,
    branch: Annotated[str | None, Form()] = None,
) -> dict[str, Any]:
    name = file.filename or ""
    data = await file.read(UPLOAD_MAX_BYTES + 1)
    if len(data) > UPLOAD_MAX_BYTES:
        raise MirsadError(ErrorCode.UPLOAD_TOO_LARGE, {"file": name, "max_mb": UPLOAD_MAX_BYTES // (1024 * 1024)})

    # The branch: the one chosen, or the one the file name says. Never guessed; if the two
    # disagree, the file is not stored until they agree.
    parsed = parse_file_name(name)
    from_name = parsed.branch if parsed else None
    if branch and from_name and branch != from_name:
        raise MirsadError(ErrorCode.UPLOAD_BRANCH_MISMATCH, {"file": name, "from_name": from_name, "chosen": branch})
    code = branch or from_name
    with engine().begin() as conn:
        branch_id = repo.branch_id(conn, code) if code else None
        if branch_id is None:
            raise MirsadError(ErrorCode.UPLOAD_BRANCH_UNKNOWN, {"file": name, "branch": code})
        upload_id = repo.store_upload(conn, branch_id, name, data, by=user.username)

    background.add_task(read_in_background, upload_id)
    return {"id": upload_id, "status": "received"}


@router.get("/uploads/{upload_id}")
def get_upload(upload_id: int, _: Reader) -> dict[str, Any]:
    with engine().connect() as conn:
        found = repo.summary(conn, upload_id)
    if found is None:
        raise MirsadError(ErrorCode.UPLOAD_NOT_FOUND, {"id": upload_id})
    return found
