"""Loads seed files through the same path a person's upload takes (M-024): stored, then
read by the same job, one at a time, in the order they would arrive. Nothing is written
around the pipeline, so what the screens show is what the pipeline made of them."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import Engine, func, select

from app.models import Upload
from app.pipeline.ingest import process_upload
from app.repositories import uploads as repo
from app.seed import SeedFile

SEEDED_BY = "seed"  # uploaded_by on every seed file: never mistaken for Rania's


class NotEmpty(Exception):
    """The database already holds uploads: seeding is for a fresh one, and nothing is
    ever deleted to make room (NN-7)."""


def load(engine: Engine, files: list[SeedFile], progress: Callable[[int, int, str], None] | None = None) -> list[int]:
    with engine.connect() as conn:
        if conn.execute(select(func.count()).select_from(Upload)).scalar_one():
            raise NotEmpty
    ids = []
    for i, f in enumerate(files, 1):
        with engine.begin() as conn:
            branch = repo.branch_id(conn, f.branch)
            if branch is None:
                raise ValueError(f"unknown branch {f.branch}")
            upload = repo.store_upload(conn, branch, f.name, f.data, by=SEEDED_BY)
        process_upload(engine, upload)
        ids.append(upload)
        if progress:
            progress(i, len(files), f.name)
    return ids
