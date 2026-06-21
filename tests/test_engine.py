"""Tests for WorkflowEngine."""

import pytest
import asyncio
from obvian.core import PetriNet
from obvian.agent import Agent
from obvian.task import Task, TaskStatus
from obvian.engine import WorkflowEngine


class TestWorkflowEngine:
    def _simple_net(self):
        net = PetriNet("test")
        net.add_place("start", tokens=1)
        net.add_place("end")
        net.add_transition("go", inputs=["start"], outputs=["end"])
        return net

    def test_step_fires_transition(self):
        net = self._simple_net()
        engine = WorkflowEngine(net)
        assert engine.step()
        assert net.marking() == {"start": 0, "end": 1}

    def test_step_returns_false_when_stuck(self):
        net = self._simple_net()
        engine = WorkflowEngine(net)
        engine.step()
        assert not engine.step()

    def test_run_completes_pipeline(self):
        net = PetriNet("pipe")
        net.add_place("a", tokens=1)
        net.add_place("b")
        net.add_place("c")
        net.add_transition("t1", inputs=["a"], outputs=["b"])
        net.add_transition("t2", inputs=["b"], outputs=["c"])

        engine = WorkflowEngine(net)
        result = engine.run()
        assert result == {"a": 0, "b": 0, "c": 1}
        assert engine.history == ["t1", "t2"]

    def test_run_with_agent_and_task(self):
        net = self._simple_net()
        engine = WorkflowEngine(net)

        agent = Agent("worker")
        agent.register("process", lambda task: "processed")
        engine.add_agent(agent)

        task = Task("work", requirements={"process"})
        engine.add_task("go", task)

        engine.run()
        assert task.status == TaskStatus.COMPLETED
        assert task.result == "processed"

    def test_task_fails_when_no_agent(self):
        net = self._simple_net()
        engine = WorkflowEngine(net)

        task = Task("work", requirements={"missing"})
        engine.add_task("go", task)

        engine.run()
        assert task.status == TaskStatus.FAILED

    def test_max_steps_respected(self):
        net = PetriNet("loop")
        p = net.add_place("p", tokens=100)
        net.add_place("sink")
        net.add_transition("drain", inputs=["p"], outputs=["sink"])

        engine = WorkflowEngine(net)
        engine.run(max_steps=3)
        assert p.tokens == 97

    @pytest.mark.asyncio
    async def test_run_async(self):
        net = PetriNet("async_test")
        net.add_place("start", tokens=1)
        net.add_place("end")
        net.add_transition("go", inputs=["start"], outputs=["end"])

        engine = WorkflowEngine(net)
        result = await engine.run_async()
        assert result == {"start": 0, "end": 1}
