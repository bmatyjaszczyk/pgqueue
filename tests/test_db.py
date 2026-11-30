import pgqueue.db


def test_connection():
    with pgqueue.db.connect() as conn:
        result = conn.execute("SELECT 1").fetchone()
        assert result == (1,)
