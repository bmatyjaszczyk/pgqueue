import psycopg
import pytest

from pgqueue import aqueue


async def status_of(aconn: psycopg.AsyncConnection, job_id: int) -> tuple[str, int]:
    cursor = await aconn.execute(
        "SELECT status, attempts FROM jobs WHERE job_id = %s", (job_id,)
    )
    row = await cursor.fetchone()
    assert row is not None
    return row


async def test_enqueue_returns_id_of_pending_job(aconn: psycopg.AsyncConnection):
    job_id = await aqueue.enqueue(aconn, "async_job", {"to": "a@b.pl"})

    assert await status_of(aconn, job_id) == ("pending", 0)


async def test_claim_returns_oldest_job_then_none(aconn: psycopg.AsyncConnection):
    first_id = await aqueue.enqueue(aconn, "async_job", {"n": 1})
    second_id = await aqueue.enqueue(aconn, "async_job", {"n": 2})

    first = await aqueue.claim(aconn)
    second = await aqueue.claim(aconn)

    assert first is not None and first.job_id == first_id
    assert first.payload == {"n": 1}
    assert second is not None and second.job_id == second_id
    assert await aqueue.claim(aconn) is None
    assert await status_of(aconn, first_id) == ("running", 1)


async def test_set_status_marks_running_job(aconn: psycopg.AsyncConnection):
    job_id = await aqueue.enqueue(aconn, "async_job", {})
    await aqueue.claim(aconn)

    await aqueue.set_status(aconn, job_id, "done")

    assert await status_of(aconn, job_id) == ("done", 1)


async def test_set_status_ignores_job_that_is_not_running(
    aconn: psycopg.AsyncConnection, caplog: pytest.LogCaptureFixture
):
    job_id = await aqueue.enqueue(aconn, "async_job", {})

    await aqueue.set_status(aconn, job_id, "done")

    assert await status_of(aconn, job_id) == ("pending", 0)
    assert "no longer running" in caplog.text
