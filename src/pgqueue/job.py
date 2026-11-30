from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Job:
    job_id: int
    name: str
    payload: dict[str, Any]
