import threading
from typing import Any

import psycopg
import pytest
from psycopg_pool import AsyncConnectionPool

from pgqueue import aqueue
from pgqueue.aworker import run_once
from pgqueue.registry import task


async def status_of(aconn: psycopg.AsyncConnection, job_id: int) -> str:
    cursor = await aconn.execute("SELECT status FROM jobs WHERE job_id = %s", (job_id,))
    row = await cursor.fetchone()
    assert row is not None
    return row[0]


async def test_returns_false_on_empty_queue(
    pool: AsyncConnectionPool, aconn: psycopg.AsyncConnection
):
    assert await run_once(pool) is False


async def test_async_task_is_awaited_and_marked_done(
    pool: AsyncConnectionPool, aconn: psycopg.AsyncConnection
):
    calls: list[dict[str, Any]] = []

    @task
    async def aworker_async_ok(payload: dict[str, Any]) -> None:
        calls.append(payload)

    job_id = await aqueue.enqueue(aconn, "aworker_async_ok", {"n": 1})

    assert await run_once(pool) is True
    assert calls == [{"n": 1}]
    assert await status_of(aconn, job_id) == "done"


async def test_sync_task_runs_in_a_thread(
    pool: AsyncConnectionPool, aconn: psycopg.AsyncConnection
):
    threads: list[threading.Thread] = []

    @task
    def aworker_sync_ok(payload: dict[str, Any]) -> None:
        threads.append(threading.current_thread())

    job_id = await aqueue.enqueue(aconn, "aworker_sync_ok", {})

    assert await run_once(pool) is True
    assert threads and threads[0] is not threading.main_thread()
    assert await status_of(aconn, job_id) == "done"


async def test_failing_task_is_marked_failed(
    pool: AsyncConnectionPool,
    aconn: psycopg.AsyncConnection,
    caplog: pytest.LogCaptureFixture,
):
    @task
    async def aworker_boom(payload: dict[str, Any]) -> None:
        raise RuntimeError("boom")

    job_id = await aqueue.enqueue(aconn, "aworker_boom", {})

    assert await run_once(pool) is True
    assert await status_of(aconn, job_id) == "failed"
    assert "aworker_boom" in caplog.text


async def test_unknown_task_is_marked_failed(
    pool: AsyncConnectionPool, aconn: psycopg.AsyncConnection
):
    job_id = await aqueue.enqueue(aconn, "aworker_never_registered", {})

    assert await run_once(pool) is True
    assert await status_of(aconn, job_id) == "failed"
