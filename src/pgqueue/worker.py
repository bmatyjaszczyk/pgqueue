import argparse
import importlib
import logging
import multiprocessing
import os
import time

import psycopg

from pgqueue import db
from pgqueue.queue import claim
from pgqueue.registry import get_task, registered_names

logger = logging.getLogger(__name__)

TASKS_ENV = "PGQUEUE_TASKS"


def load_tasks() -> None:
    modules = os.environ.get(TASKS_ENV)
    if not modules:
        raise SystemExit(f"{TASKS_ENV} is not set, e.g. {TASKS_ENV}=myapp.tasks")

    for name in modules.split(","):
        importlib.import_module(name.strip())

    names = registered_names()
    if not names:
        raise SystemExit(f"No tasks registered after importing {modules!r}")
    logger.info("loaded tasks: %s", ", ".join(names))


def complete(conn: psycopg.Connection, job_id: int) -> None:
    _set_status(conn, job_id=job_id, status="done")


def fail(conn: psycopg.Connection, job_id: int) -> None:
    _set_status(conn, job_id=job_id, status="failed")


def _set_status(conn: psycopg.Connection, job_id: int, status: str) -> None:

    sql = """
        UPDATE jobs
        SET status = %s
        WHERE job_id = %s and status = 'running'
    """

    cursor = conn.execute(sql, (status, job_id))
    if cursor.rowcount == 0:
        logger.warning("job %s: not marked %r, it is no longer running", job_id, status)


def run_once(conn: psycopg.Connection) -> bool:
    job = claim(conn)

    if job is None:
        return False

    try:
        task = get_task(job.name)
        task(job.payload)
    except Exception:
        logger.exception("job %s (%s) failed", job.job_id, job.name)
        fail(conn, job.job_id)
    else:
        complete(conn, job.job_id)

    return True


def run_worker(conn: psycopg.Connection, poll_interval: float = 1.0) -> None:
    while True:
        if not run_once(conn):
            time.sleep(poll_interval)


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(processName)s %(name)s: %(message)s",
    )


def _worker_process() -> None:
    _setup_logging()
    load_tasks()
    with db.connect(autocommit=True) as conn:
        logger.info("worker started")
        try:
            run_worker(conn)
        except KeyboardInterrupt:
            logger.info("worker stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description="pgqueue worker")
    parser.add_argument(
        "--workers", type=int, default=1, help="number of worker processes"
    )
    args = parser.parse_args()

    _setup_logging()
    load_tasks()

    processes = [
        multiprocessing.Process(target=_worker_process, name=f"worker-{i}")
        for i in range(args.workers)
    ]
    for process in processes:
        process.start()

    try:
        while True:
            for i, process in enumerate(processes):
                processes[i] = _restart_process_if_died(process)
            time.sleep(1)
    except KeyboardInterrupt:
        # Ctrl+C hits every process in the group; children stop on their own,
        # the parent just waits for them to finish.
        for process in processes:
            process.join()


def _restart_process_if_died(
    process: multiprocessing.Process,
) -> multiprocessing.Process:
    if not process.is_alive():
        logger.error(
            "Worker %s died with code: %s. Restarting", process.name, process.exitcode
        )
        new_process = multiprocessing.Process(target=_worker_process, name=process.name)
        new_process.start()
        return new_process
    return process


if __name__ == "__main__":
    main()
