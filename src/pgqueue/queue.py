from importlib.resources import files
from typing import Any

import psycopg
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from pgqueue.job import Job

CLAIM_SQL = """
        UPDATE jobs
        SET status = 'running', attempts = attempts + 1
        WHERE job_id = (
            SELECT job_id
            FROM jobs
            WHERE status = 'pending'
            ORDER BY job_id
            LIMIT 1
            FOR UPDATE SKIP LOCKED
        )
        RETURNING job_id, name, payload
    """

ENQUEUE_SQL = """
        INSERT into jobs (name, payload) VALUES (%s, %s) RETURNING job_id
    """

SET_STATUS_SQL = """
        UPDATE jobs
        SET status = %s
        WHERE job_id = %s and status = 'running'
    """


def migrate(conn: psycopg.Connection) -> None:
    sql = files("pgqueue.migrations").joinpath("1.sql").read_text()
    conn.execute(sql)


def enqueue(conn: psycopg.Connection, name: str, payload: dict[str, Any]) -> int:
    job_id = conn.execute(ENQUEUE_SQL, (name, Jsonb(payload))).fetchone()[0]
    return job_id


def claim(conn: psycopg.Connection) -> Job | None:
    with conn.transaction(), conn.cursor(row_factory=class_row(Job)) as cursor:
        cursor.execute(CLAIM_SQL)
        return cursor.fetchone()
