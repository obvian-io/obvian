"""Tests for Agent and Task."""

import pytest
from obvian.agent import Agent
from obvian.task import Task, TaskStatus


class TestAgent:
    def test_can_handle_matching_task(self):
        agent = Agent("a", capabilities={"read", "write"})
        task = Task("t", requirements={"read"})
        assert agent.can_handle(task)

    def test_cannot_handle_missing_capability(self):
        agent = Agent("a", capabilities={"read"})
        task = Task("t", requirements={"read", "write"})
        assert not agent.can_handle(task)

    def test_execute_calls_handler(self):
        agent = Agent("a")
        agent.register("fetch", lambda task: {"data": 42})
        task = Task("t", requirements={"fetch"})
        result = agent.execute(task)
        assert result == {"data": 42}

    def test_execute_missing_capability_raises(self):
        agent = Agent("a", capabilities={"read"})
        task = Task("t", requirements={"write"})
        with pytest.raises(ValueError, match="missing capabilities"):
            agent.execute(task)


class TestTask:
    def test_complete(self):
        task = Task("t")
        task.complete("done")
        assert task.status == TaskStatus.COMPLETED
        assert task.result == "done"

    def test_fail(self):
        task = Task("t")
        task.fail("oops")
        assert task.status == TaskStatus.FAILED
        assert task.error == "oops"
