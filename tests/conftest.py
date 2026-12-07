import os
from collections.abc import AsyncIterator, Iterator

import psycopg
import pytest
from psycopg_pool import AsyncConnectionPool

from pgqueue import aqueue, db, queue

TEST_DSN = "postgresql://pgqueue:pgqueue@localhost:5433/pgqueue_test"

# Runs on import, before any test connects. Overrides PGQUEUE_DSN from the
# shell/.env so tests never touch the dev database.
os.environ["PGQUEUE_DSN"] = os.environ.get("PGQUEUE_TEST_DSN", TEST_DSN)


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    with db.connect(autocommit=True) as conn:
        queue.migrate(conn)
        conn.execute("TRUNCATE jobs")
        yield conn


@pytest.fixture
async def aconn() -> AsyncIterator[psycopg.AsyncConnection]:
    async with await db.connect_async(autocommit=True) as aconn:
        await aqueue.migrate(aconn)
        await aconn.execute("TRUNCATE jobs")
        yield aconn


@pytest.fixture
async def pool() -> AsyncIterator[AsyncConnectionPool]:
    async with db.create_pool(max_size=2) as pool:
        async with pool.connection() as conn:
            await aqueue.migrate(conn)
            await conn.execute("TRUNCATE jobs")
        yield pool
