"""Run a goal through worker adapters under a hard budget cap.

    PYTHONPATH=src python3 examples/worker_demo.py

Uses the deterministic mock worker: no model, no API keys, no network.
To plug in a real model, wrap it in CallableWorkerAdapter — the callable
receives only the task packet; any credentials stay inside your adapter.
"""
from swarm650.orchestrator import Captain650
from swarm650.workers import CallableWorkerAdapter

# A stand-in "model": replace this callable with a real provider call.
my_model = CallableWorkerAdapter(
    name="my-model",
    fn=lambda task: (f"[{task.role}] done: {task.title}",
                     ["example evidence"], 4),
    estimate=lambda task: 4,
)

result = Captain650(10000).run_goal_with_workers(
    "Design a public AI research lab", budget_credits=100, worker=my_model)
print({k: result[k] for k in
       ("accepted", "completed_tasks", "budget", "stopped_reason")})
