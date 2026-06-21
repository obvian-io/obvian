"""Agent: an entity with capabilities that can execute tasks."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable

from obvian.task import Task


@dataclass
class Agent:
    """An agent with a set of capabilities that can be matched to task requirements."""

    name: str
    capabilities: set[str] = field(default_factory=set)
    _handlers: dict[str, Callable[..., Any]] = field(default_factory=dict)

    def register(self, capability: str, handler: Callable[..., Any]) -> None:
        """Register a handler for a capability."""
        self.capabilities.add(capability)
        self._handlers[capability] = handler

    def can_handle(self, task: Task) -> bool:
        """Check if this agent has all capabilities required by the task."""
        return task.requirements.issubset(self.capabilities)

    def execute(self, task: Task) -> Any:
        """Execute a task synchronously using the matching handler."""
        if not self.can_handle(task):
            missing = task.requirements - self.capabilities
            raise ValueError(
                f"Agent '{self.name}' missing capabilities: {missing}"
            )
        # Use the first matching requirement's handler
        for req in task.requirements:
            if req in self._handlers:
                return self._handlers[req](task)
        raise RuntimeError(f"No handler found for task '{task.name}'")

    async def execute_async(self, task: Task) -> Any:
        """Execute a task asynchronously."""
        result = self.execute(task)
        if asyncio.iscoroutine(result):
            return await result
        return result

    def __repr__(self) -> str:
        return f"Agent({self.name!r}, capabilities={self.capabilities})"
