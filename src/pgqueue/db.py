import os

import psycopg

DEFAULT_DSN = "postgresql://pgqueue:pgqueue@localhost:5433/pgqueue"


def connect(autocommit: bool = False) -> psycopg.Connection:
    dsn = os.environ.get("PGQUEUE_DSN", DEFAULT_DSN)
    return psycopg.connect(dsn, autocommit=autocommit)
