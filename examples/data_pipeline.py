#!/usr/bin/env python3
"""
Data processing pipeline example using Obvian.

This pipeline demonstrates a 3-stage workflow:
  [raw_data] -> fetch -> [fetched] -> transform -> [transformed] -> summarize -> [done]

Three agents handle the stages:
  - Fetcher: simulates pulling raw data
  - Transformer: cleans and normalizes the data
  - Summarizer: produces a summary report
"""

from obvian import PetriNet, Agent, Task, WorkflowEngine


def main() -> None:
    # --- Build the Petri net ---
    net = PetriNet("data_pipeline")

    net.add_place("raw_data", tokens=1)  # initial state: data is available
    net.add_place("fetched")
    net.add_place("transformed")
    net.add_place("done")

    net.add_transition("fetch", inputs=["raw_data"], outputs=["fetched"])
    net.add_transition("transform", inputs=["fetched"], outputs=["transformed"])
    net.add_transition("summarize", inputs=["transformed"], outputs=["done"])

    # --- Define agents ---
    fetcher = Agent("fetcher", capabilities={"fetch"})
    fetcher.register(
        "fetch",
        lambda task: {
            "rows": [
                {"name": "Alice", "score": 92},
                {"name": "Bob", "score": 78},
                {"name": "Carol", "score": 85},
            ]
        },
    )

    transformer = Agent("transformer", capabilities={"transform"})
    transformer.register(
        "transform",
        lambda task: {
            "rows": [
                {**row, "grade": "A" if row["score"] >= 90 else "B" if row["score"] >= 80 else "C"}
                for row in task.payload.get("data", [])
            ]
        },
    )

    summarizer = Agent("summarizer", capabilities={"summarize"})
    summarizer.register(
        "summarize",
        lambda task: {
            "total": len(task.payload.get("data", [])),
            "average_score": sum(r["score"] for r in task.payload.get("data", [])) / len(task.payload["data"]),
        },
    )

    # --- Wire tasks to transitions ---
    fetch_task = Task("fetch_data", requirements={"fetch"})
    transform_task = Task(
        "transform_data",
        requirements={"transform"},
        payload={"data": [
            {"name": "Alice", "score": 92},
            {"name": "Bob", "score": 78},
            {"name": "Carol", "score": 85},
        ]},
    )
    summarize_task = Task(
        "summarize_data",
        requirements={"summarize"},
        payload={"data": [
            {"name": "Alice", "score": 92},
            {"name": "Bob", "score": 78},
            {"name": "Carol", "score": 85},
        ]},
    )

    # --- Run the workflow ---
    engine = WorkflowEngine(net)
    engine.add_agent(fetcher)
    engine.add_agent(transformer)
    engine.add_agent(summarizer)
    engine.add_task("fetch", fetch_task)
    engine.add_task("transform", transform_task)
    engine.add_task("summarize", summarize_task)

    print("Initial marking:", net.marking())
    final = engine.run()
    print("Final marking:  ", final)
    print()

    # Show results
    for name, task in [("Fetch", fetch_task), ("Transform", transform_task), ("Summarize", summarize_task)]:
        print(f"{name}: status={task.status.value}, result={task.result}")

    print()
    print("Transition history:", engine.history)


if __name__ == "__main__":
    main()
