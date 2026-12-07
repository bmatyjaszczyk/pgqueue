import os

import psycopg
from psycopg_pool import AsyncConnectionPool

DEFAULT_DSN = "postgresql://pgqueue:pgqueue@localhost:5433/pgqueue"


def _dsn() -> str:
    return os.environ.get("PGQUEUE_DSN", DEFAULT_DSN)


def connect(autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(_dsn(), autocommit=autocommit)


async def connect_async(autocommit: bool = False) -> psycopg.AsyncConnection:
    return await psycopg.AsyncConnection.connect(_dsn(), autocommit=autocommit)


def create_pool(max_size: int) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        _dsn(),
        min_size=1,
        max_size=max_size,
        kwargs={"autocommit": True},
        open=False,
    )
