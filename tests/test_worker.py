from typing import Any

import psycopg
import pytest

from pgqueue import queue
from pgqueue.registry import get_task, register
from pgqueue.worker import fail, load_tasks, run_once


def status_of(conn: psycopg.Connection, job_id: int) -> str:
    row = conn.execute(
        "SELECT status FROM jobs WHERE job_id = %s", (job_id,)
    ).fetchone()
    assert row is not None
    return row[0]


def test_run_once_returns_false_on_empty_queue(conn: psycopg.Connection):
    assert run_once(conn) is False


def test_successful_task_is_marked_done(conn: psycopg.Connection):
    calls: list[dict[str, Any]] = []

    def record(payload: dict[str, Any]) -> None:
        calls.append(payload)

    register("worker_ok", record)
    job_id = queue.enqueue(conn, "worker_ok", {"to": "a@b.pl"})

    assert run_once(conn) is True
    assert calls == [{"to": "a@b.pl"}]
    assert status_of(conn, job_id) == "done"


def test_failing_task_is_marked_failed(
    conn: psycopg.Connection, caplog: pytest.LogCaptureFixture
):
    def boom(payload: dict[str, Any]) -> None:
        raise RuntimeError("boom")

    register("worker_boom", boom)
    job_id = queue.enqueue(conn, "worker_boom", {})

    assert run_once(conn) is True
    assert status_of(conn, job_id) == "failed"
    assert "worker_boom" in caplog.text


def test_unknown_task_is_marked_failed(conn: psycopg.Connection):
    job_id = queue.enqueue(conn, "never_registered_task", {})

    assert run_once(conn) is True
    assert status_of(conn, job_id) == "failed"


def test_run_once_processes_only_one_job(conn: psycopg.Connection):
    register("worker_single", lambda payload: None)
    first_id = queue.enqueue(conn, "worker_single", {})
    second_id = queue.enqueue(conn, "worker_single", {})

    run_once(conn)

    assert status_of(conn, first_id) == "done"
    assert status_of(conn, second_id) == "pending"


def test_load_tasks_imports_modules_from_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PGQUEUE_TASKS", "pgqueue.example_tasks")

    load_tasks()

    assert get_task("send_email") is not None


def test_load_tasks_exits_when_env_missing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("PGQUEUE_TASKS", raising=False)

    with pytest.raises(SystemExit):
        load_tasks()


def test_status_is_not_overwritten_when_job_is_not_running(
    conn: psycopg.Connection, caplog: pytest.LogCaptureFixture
):
    job_id = queue.enqueue(conn, "worker_late", {})
    conn.execute("UPDATE jobs SET status = 'done' WHERE job_id = %s", (job_id,))

    fail(conn, job_id)

    assert status_of(conn, job_id) == "done"
    assert any(r.levelname == "WARNING" for r in caplog.records)
    assert str(job_id) in caplog.text
