import psycopg

from pgqueue import db, queue


def test_enqueue_inserts_pending_job(conn: psycopg.Connection):
    job_id = queue.enqueue(conn, "send_email", {"to": "a@b.pl"})

    result = conn.execute(
        "SELECT name, payload, status, attempts FROM jobs WHERE job_id = %s",
        (job_id,),
    ).fetchone()

    assert result == ("send_email", {"to": "a@b.pl"}, "pending", 0)


def test_claim_takes_oldest_pending_job(conn: psycopg.Connection):
    first_id = queue.enqueue(conn, "send_email", {"to": "a@b.pl"})
    second_id = queue.enqueue(conn, "send_email", {"to": "c@d.pl"})

    job = queue.claim(conn)

    assert job is not None
    assert job.job_id == first_id
    assert job.name == "send_email"
    assert job.payload == {"to": "a@b.pl"}

    second = queue.claim(conn)
    assert second is not None
    assert second.job_id == second_id

    assert queue.claim(conn) is None


def test_claim_is_committed_and_visible_to_other_connections(
    conn: psycopg.Connection,
):
    job_id = queue.enqueue(conn, "send_email", {"to": "a@b.pl"})

    queue.claim(conn)

    with db.connect() as other:
        row = other.execute(
            "SELECT status, attempts FROM jobs WHERE job_id = %s", (job_id,)
        ).fetchone()

    assert row == ("running", 1)
