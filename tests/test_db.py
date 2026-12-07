import pgqueue.db


def test_connection():
    with pgqueue.db.connect() as conn:
        result = conn.execute("SELECT 1").fetchone()
        assert result == (1,)


async def test_pool_lends_autocommit_connections():
    async with (
        pgqueue.db.create_pool(max_size=2) as pool,
        pool.connection() as conn,
    ):
        cursor = await conn.execute("SELECT 1")
        assert await cursor.fetchone() == (1,)
        assert conn.autocommit is True
