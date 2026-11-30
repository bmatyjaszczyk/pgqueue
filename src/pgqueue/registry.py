from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import psycopg

from pgqueue import queue

type TaskFn = Callable[[dict[str, Any]], None]


_tasks: dict[str, TaskFn] = {}


@dataclass(frozen=True)
class Task:
    name: str
    fn: TaskFn

    def __call__(self, payload: dict[str, Any]) -> None:
        self.fn(payload)

    def enqueue(self, conn: psycopg.Connection, payload: dict[str, Any]) -> int:
        return queue.enqueue(conn, self.name, payload)


def register(name: str, fn: TaskFn) -> None:
    if name in _tasks:
        raise ValueError(f"Task {name} already registered.")
    _tasks[name] = fn


def get_task(name: str) -> TaskFn:
    if name in _tasks:
        return _tasks[name]
    raise KeyError(f"Task {name} is not registered.")


def registered_names() -> list[str]:
    return sorted(_tasks)


def task(fn: TaskFn) -> Task:
    t = Task(fn.__name__, fn)
    register(t.name, t)

    return t
