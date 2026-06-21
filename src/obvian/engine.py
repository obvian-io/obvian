"""WorkflowEngine: executes a Petri net workflow with agents and tasks."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from obvian.core import PetriNet, Transition
from obvian.agent import Agent
from obvian.task import Task, TaskStatus

logger = logging.getLogger(__name__)


class WorkflowEngine:
    """Drives Petri net execution, dispatching tasks to capable agents."""

    def __init__(self, net: PetriNet) -> None:
        self.net = net
        self.agents: list[Agent] = []
        self.tasks: dict[str, Task] = {}
        self.history: list[str] = []
        self.max_steps: int = 1000

    def add_agent(self, agent: Agent) -> None:
        self.agents.append(agent)

    def add_task(self, transition_name: str, task: Task) -> None:
        """Bind a task to a transition — the task executes when the transition fires."""
        self.tasks[transition_name] = task

    def find_agent(self, task: Task) -> Agent | None:
        """Find the first agent capable of handling a task."""
        for agent in self.agents:
            if agent.can_handle(task):
                return agent
        return None

    def step(self) -> bool:
        """Execute one step: fire one enabled transition. Returns False if no progress."""
        enabled = self.net.enabled_transitions()
        if not enabled:
            return False

        transition = enabled[0]
        self._fire(transition)
        return True

    def run(self, max_steps: int | None = None) -> dict[str, int]:
        """Run the workflow until no transitions are enabled or max_steps reached."""
        limit = max_steps or self.max_steps
        steps = 0
        while steps < limit:
            if not self.step():
                break
            steps += 1
        logger.info("Workflow completed after %d steps", steps)
        return self.net.marking()

    async def run_async(self, max_steps: int | None = None) -> dict[str, int]:
        """Run the workflow asynchronously."""
        limit = max_steps or self.max_steps
        steps = 0
        while steps < limit:
            enabled = self.net.enabled_transitions()
            if not enabled:
                break

            # Fire all enabled transitions concurrently
            await asyncio.gather(
                *[self._fire_async(t) for t in enabled]
            )
            steps += 1

        logger.info("Async workflow completed after %d steps", steps)
        return self.net.marking()

    def _fire(self, transition: Transition) -> Any:
        """Fire a transition, executing its bound task if one exists."""
        task = self.tasks.get(transition.name)
        result = None

        if task:
            agent = self.find_agent(task)
            if agent is None:
                task.fail(f"No agent available for task '{task.name}'")
                logger.warning("No agent for task '%s'", task.name)
            else:
                task.status = TaskStatus.RUNNING
                try:
                    result = agent.execute(task)
                    task.complete(result)
                    logger.info(
                        "Agent '%s' completed task '%s'", agent.name, task.name
                    )
                except Exception as exc:
                    task.fail(str(exc))
                    logger.error(
                        "Task '%s' failed: %s", task.name, exc
                    )

        transition.fire()
        self.history.append(transition.name)
        return result

    async def _fire_async(self, transition: Transition) -> Any:
        """Fire a transition asynchronously."""
        task = self.tasks.get(transition.name)
        result = None

        if task:
            agent = self.find_agent(task)
            if agent is None:
                task.fail(f"No agent available for task '{task.name}'")
            else:
                task.status = TaskStatus.RUNNING
                try:
                    result = await agent.execute_async(task)
                    task.complete(result)
                except Exception as exc:
                    task.fail(str(exc))

        transition.fire()
        self.history.append(transition.name)
        return result
