"""Task: a unit of work with requirements and payload."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    """A unit of work that requires specific capabilities to execute."""

    name: str
    requirements: set[str] = field(default_factory=set)
    payload: dict[str, Any] = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: str | None = None

    def complete(self, result: Any) -> None:
        self.status = TaskStatus.COMPLETED
        self.result = result

    def fail(self, error: str) -> None:
        self.status = TaskStatus.FAILED
        self.error = error

    def __repr__(self) -> str:
        return f"Task({self.name!r}, status={self.status.value})"
