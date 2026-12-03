"""The database connection: one engine, configured from the environment.

``DATABASE_URL`` is set by Docker Compose and CI. The plain ``postgresql://`` form
that Compose and most tools use is mapped to the psycopg 3 driver here, so no
other file needs to know which driver is installed.
"""

from __future__ import annotations

import os
from functools import lru_cache

from sqlalchemy import Engine, create_engine


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


@lru_cache(maxsize=1)
def engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)
