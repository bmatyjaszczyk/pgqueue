from typing import Any

import psycopg
import pytest

from pgqueue.registry import Task, get_task, register, task


def dummy_task(payload: dict[str, Any]) -> None:
    pass


def test_registered_task_can_be_retrieved():
    register("retrieve_me", dummy_task)

    assert get_task("retrieve_me") is dummy_task


def test_duplicate_name_raises():
    register("duplicate", dummy_task)

    with pytest.raises(ValueError):
        register("duplicate", dummy_task)


def test_unknown_name_raises():
    with pytest.raises(KeyError):
        get_task("never_registered")


def test_task_decorator_registers_under_function_name():
    @task
    def deco_registered(payload: dict[str, Any]) -> None:
        pass

    assert isinstance(deco_registered, Task)
    assert deco_registered.name == "deco_registered"
    assert get_task("deco_registered") is deco_registered


def test_decorated_task_is_still_callable():
    calls: list[dict[str, Any]] = []

    @task
    def deco_callable(payload: dict[str, Any]) -> None:
        calls.append(payload)

    deco_callable({"x": 1})

    assert calls == [{"x": 1}]


def test_task_enqueue_inserts_job_with_task_name(conn: psycopg.Connection):
    @task
    def deco_enqueue(payload: dict[str, Any]) -> None:
        pass

    job_id = deco_enqueue.enqueue(conn, {"to": "a@b.pl"})

    row = conn.execute(
        "SELECT name, payload, status FROM jobs WHERE job_id = %s", (job_id,)
    ).fetchone()
    assert row == ("deco_enqueue", {"to": "a@b.pl"}, "pending")


def test_task_decorator_rejects_duplicate_name():
    @task
    def deco_duplicate(payload: dict[str, Any]) -> None:
        pass

    with pytest.raises(ValueError):

        @task
        def deco_duplicate(payload: dict[str, Any]) -> None:
            pass
