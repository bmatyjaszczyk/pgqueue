import os
from collections.abc import Iterator

import psycopg
import pytest

from pgqueue import db, queue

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
