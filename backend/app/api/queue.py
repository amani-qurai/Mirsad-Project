"""The resolve queue (M-014, D-027). HTTP only.

GET /queue: everything waiting on a person. POST /queue/products/answer: «this spelling is
that product», or «a product we did not have». POST /queue/vat/answer: «add VAT to this
branch's pre-VAT amounts». POST /queue/date-format/answer: «this file's new date format is
right» (M-016). POST /resolutions/{id}/reverse: take any answer back. GET /resolutions: who decided what, and when, including what was reversed.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.api.auth import Reader, Resolver
from app.config import VAT_RATE
from app.db import engine
from app.errors import ErrorCode, MirsadError
from app.pipeline import resolve
from app.repositories import questions as repo

router = APIRouter()



class ProductAnswer(BaseModel):
    """Names the question as the queue shows it (spelling and the code the rows arrived
    with), and answers it: ``product_id``, or ``new_product: true``, exactly one. A missing
    product_id is never read as «new»: the destructive reading is never the default for a
    field that was not sent (Imam's review of #16)."""

    spelling: Annotated[str, StringConstraints(min_length=1)]
    product_code: str | None = None
    product_id: int | None = None
    new_product: bool = False


class VatAnswer(BaseModel):
    branch: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    # A fraction (0.16), suggested by the question; a person may decide another (D-021).
    rate: Annotated[Decimal, Field(gt=0, lt=1, max_digits=5, decimal_places=4)] = VAT_RATE


class DateFormatAnswer(BaseModel):
    upload_id: int


@router.get("/queue")
def get_queue(_: Reader) -> dict[str, Any]:
    return resolve.queue(engine())


@router.post("/queue/products/answer", status_code=201)
def answer_product(body: ProductAnswer, user: Resolver) -> dict[str, Any]:
    if (body.product_id is None) == (not body.new_product):
        raise MirsadError(ErrorCode.REQUEST_INVALID, {"fields": "product_id, new_product"})
    resolution, settled = resolve.answer_product(
        engine(), spelling=body.spelling, code=body.product_code, product_id=body.product_id, by=user.username
    )
    return {"resolution": resolution, "rows_settled": settled}


@router.post("/queue/vat/answer", status_code=201)
def answer_vat(body: VatAnswer, user: Resolver) -> dict[str, Any]:
    resolution, uploads = resolve.answer_vat(engine(), branch=body.branch, rate=body.rate, by=user.username)
    return {"resolution": resolution, "uploads": uploads}


@router.post("/queue/date-format/answer", status_code=201)
def answer_date_format(body: DateFormatAnswer, user: Resolver) -> dict[str, Any]:
    return {"resolution": resolve.answer_date_format(engine(), upload_id=body.upload_id, by=user.username)}


@router.post("/resolutions/{resolution_id}/reverse")
def reverse(resolution_id: int, user: Resolver) -> dict[str, Any]:
    resolve.reverse(engine(), resolution_id, user.username)
    return {"resolution": resolution_id, "reversed": True}


@router.get("/resolutions")
def list_resolutions(_: Reader) -> list[dict[str, Any]]:
    with engine().connect() as conn:
        return repo.answers(conn)
