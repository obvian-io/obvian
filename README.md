# Obvian

AI agent orchestration using Petri nets.

Obvian lets you model agent workflows as Petri nets — a well-understood formalism for concurrent systems. Agents have capabilities, tasks have requirements, and the engine matches them automatically as the workflow executes.

## Install

```bash
pip install -e ".[dev]"
```

## Quickstart

```python
from obvian import PetriNet, Agent, Task, WorkflowEngine

# 1. Define the workflow as a Petri net
net = PetriNet("my_pipeline")
net.add_place("input", tokens=1)
net.add_place("output")
net.add_transition("process", inputs=["input"], outputs=["output"])

# 2. Create an agent with capabilities
agent = Agent("worker", capabilities={"process"})
agent.register("process", lambda task: f"processed: {task.payload}")

# 3. Create a task with requirements
task = Task("my_task", requirements={"process"}, payload={"data": [1, 2, 3]})

# 4. Run the workflow
engine = WorkflowEngine(net)
engine.add_agent(agent)
engine.add_task("process", task)
engine.run()

print(task.result)  # "processed: {'data': [1, 2, 3]}"
```

## Concepts

- **Place** — holds tokens representing state (e.g., "data is ready", "processing complete")
- **Transition** — fires when input places have tokens; can have guard conditions and actions
- **PetriNet** — the workflow graph connecting places and transitions
- **Agent** — has capabilities and handlers; executes tasks it's qualified for
- **Task** — a unit of work with requirements that get matched to agent capabilities
- **WorkflowEngine** — drives execution, dispatching tasks to agents as transitions fire

## Async Support

```python
import asyncio

async def main():
    # ... set up net, agents, tasks ...
    result = await engine.run_async()

asyncio.run(main())
```

## Examples

Run the data pipeline example:

```bash
python examples/data_pipeline.py
```

## Tests

```bash
pytest tests/ -v
```

## License

MIT
