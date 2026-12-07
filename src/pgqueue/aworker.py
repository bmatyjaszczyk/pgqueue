import asyncio
import logging

from psycopg_pool import AsyncConnectionPool

from pgqueue import aqueue
from pgqueue.registry import get_task

logger = logging.getLogger(__name__)


async def run_once(pool: AsyncConnectionPool) -> bool:
    async with pool.connection() as conn:
        job = await aqueue.claim(conn)

    if job is None:
        return False

    try:
        task = get_task(job.name)
        if task.is_async:
            await task(job.payload)
        else:
            # A blocking sync task runs in a thread so the event loop stays free.
            await asyncio.to_thread(task, job.payload)
    except Exception:
        logger.exception("job %s (%s) failed", job.job_id, job.name)
        async with pool.connection() as conn:
            await aqueue.set_status(conn, job.job_id, "failed")
    else:
        async with pool.connection() as conn:
            await aqueue.set_status(conn, job.job_id, "done")

    return True
