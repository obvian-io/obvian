# Obvian

**Petri net-based orchestration for reliable agentic workflows.**

Obvian models agent workflows as Petri nets — a mathematical formalism for concurrent systems with decades of theoretical foundation. This gives you formal guarantees that ad-hoc state machines and graph-based frameworks cannot: deadlock-freedom, liveness, boundedness, and verifiable invariants — all checked *before* your workflow runs.

## Why Petri Nets?

Current agent orchestration frameworks (LangGraph, CrewAI, Temporal) verify correctness empirically through testing. Obvian verifies it analytically through formal methods:

- **Deadlock detection** before deployment, not at runtime
- **Liveness guarantees** — no workflow component gets permanently stuck
- **Boundedness analysis** — resource consumption stays within limits
- **Custom invariants** — "human approval precedes any payment", "at most 3 concurrent API calls"

## Features

- **Verification engine** — static analysis of workflow properties via reachability graph exploration
- **Human-in-the-loop** — model human decision points with timeouts, escalation, and context preservation
- **Durable execution** — PostgreSQL persistence with crash recovery
- **Agent capability matching** — agents have capabilities, tasks have requirements, the engine matches automatically
- **Evaluation framework** — comparative benchmarking against other orchestration frameworks

## Install

```bash
pip install -e ".[dev]"
```

## Quickstart

```python
from obvian import PetriNet, Agent, Task, WorkflowEngine

# Define the workflow as a Petri net
net = PetriNet("my_pipeline")
net.add_place("input", tokens=1)
net.add_place("output")
net.add_transition("process", inputs=["input"], outputs=["output"])

# Create an agent with capabilities
agent = Agent("worker", capabilities={"process"})
agent.register("process", lambda task: f"processed: {task.payload}")

# Create a task and run
task = Task("my_task", requirements={"process"}, payload={"data": [1, 2, 3]})
engine = WorkflowEngine(net)
engine.add_agent(agent)
engine.add_task("process", task)
engine.run()
```

## Verification

```python
from obvian.verification import VerificationEngine

verifier = VerificationEngine(net)
result = verifier.verify()

print(result.is_deadlock_free)  # True
print(result.is_live)           # True
print(result.is_bounded)        # True
```

## Examples

```bash
python examples/data_pipeline.py        # Basic multi-stage pipeline
python examples/verified_workflow.py     # Workflow with formal verification
python examples/human_workflow.py        # Human-in-the-loop patterns
python examples/benchmark_example.py     # Comparative evaluation
python examples/paper_demo.py            # Full paper demonstration
```

## Tests

```bash
pytest tests/ -v
```

## Paper

> **Petri Net-Based Orchestration for Reliable Agentic Workflows**
> Rishabh Pathak, June 2026
>
> *arXiv preprint (forthcoming)*

## License

MIT
