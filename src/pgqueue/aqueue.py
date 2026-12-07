import logging
from importlib.resources import files
from typing import Any

import psycopg
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from pgqueue.job import Job
from pgqueue.queue import CLAIM_SQL, ENQUEUE_SQL, SET_STATUS_SQL

logger = logging.getLogger(__name__)


async def migrate(conn: psycopg.AsyncConnection) -> None:
    sql = files("pgqueue.migrations").joinpath("1.sql").read_text()
    await conn.execute(sql)


async def enqueue(
    conn: psycopg.AsyncConnection, name: str, payload: dict[str, Any]
) -> int:
    cursor = await conn.execute(ENQUEUE_SQL, (name, Jsonb(payload)))
    row = await cursor.fetchone()
    return row[0]


async def claim(conn: psycopg.AsyncConnection) -> Job | None:
    async with conn.transaction(), conn.cursor(row_factory=class_row(Job)) as cursor:
        await cursor.execute(CLAIM_SQL)
        return await cursor.fetchone()


async def set_status(conn: psycopg.AsyncConnection, job_id: int, status: str) -> None:
    cursor = await conn.execute(SET_STATUS_SQL, (status, job_id))
    if cursor.rowcount == 0:
        logger.warning("job %s: not marked %r, it is no longer running", job_id, status)
