import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import psycopg

from pgqueue import queue

# A task is either `def f(payload) -> None` or `async def f(payload) -> None`.
# Calling an async one returns a coroutine (Awaitable) that must be awaited.
type TaskFn = Callable[[dict[str, Any]], None | Awaitable[None]]


@dataclass(frozen=True)
class Task:
    name: str
    fn: TaskFn
    is_async: bool

    def __call__(self, payload: dict[str, Any]) -> None | Awaitable[None]:
        return self.fn(payload)

    def enqueue(self, conn: psycopg.Connection, payload: dict[str, Any]) -> int:
        return queue.enqueue(conn, self.name, payload)


_tasks: dict[str, Task] = {}


def register(t: Task) -> None:
    if t.name in _tasks:
        raise ValueError(f"Task {t.name} already registered.")
    _tasks[t.name] = t


def get_task(name: str) -> Task:
    if name in _tasks:
        return _tasks[name]
    raise KeyError(f"Task {name} is not registered.")


def registered_names() -> list[str]:
    return sorted(_tasks)


def task(fn: TaskFn) -> Task:
    t = Task(fn.__name__, fn, is_async=inspect.iscoroutinefunction(fn))
    register(t)

    return t
