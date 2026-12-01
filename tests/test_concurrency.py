import multiprocessing
from typing import Any

import psycopg

from pgqueue import db
from pgqueue.registry import task
from pgqueue.worker import run_once

JOBS = 50
WORKERS = 2


@task
def concurrency_job(payload: dict[str, Any]) -> None:
    pass


def _drain() -> None:
    # Runs in a child process: its own connection, work until the queue is empty.
    with db.connect(autocommit=True) as conn:
        while run_once(conn):
            pass


def test_parallel_workers_execute_each_job_exactly_once(conn: psycopg.Connection):
    for i in range(JOBS):
        concurrency_job.enqueue(conn, {"n": i})

    processes = [multiprocessing.Process(target=_drain) for _ in range(WORKERS)]
    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=30)

    assert [p.exitcode for p in processes] == [0] * WORKERS

    rows = conn.execute("SELECT job_id, status, attempts FROM jobs").fetchall()
    assert len(rows) == JOBS
    # attempts > 1 means two workers claimed the same job
    wrong = [row for row in rows if row[1:] != ("done", 1)]
    assert wrong == []
