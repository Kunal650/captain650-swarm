"""Run a goal through a model on your own machine (v0.6).

    # 1. Start a local OpenAI-compatible server, e.g. Ollama:
    #      ollama serve            (listens on http://localhost:11434)
    #      ollama pull llama3.1
    # 2. Then:
    PYTHONPATH=src python3 examples/local_model_demo.py

Or via the CLI:

    PYTHONPATH=src python3 -m swarm650 work --worker local \
        --model llama3.1 --endpoint http://localhost:11434/v1 \
        --goal "Design a public AI research lab" --budget 100

What leaves this machine: only the task prompt (goal, role, task,
constraints) sent to the endpoint *you* configure — loopback by
default, and the adapter refuses a non-loopback endpoint unless you
explicitly opt in. No API key is needed for a local server; if you
set one, it goes only to that endpoint as an Authorization header and
never enters a packet or the ledger. If the server is down, the run
stops gracefully with a ``worker_error`` ledger event and spends
nothing on that task. The mock worker remains the default everywhere.
"""
from swarm650.orchestrator import Captain650
from swarm650.workers import LocalModelWorker

if __name__ == "__main__":
    worker = LocalModelWorker(model="llama3.1",
                              endpoint="http://localhost:11434/v1",
                              timeout=120)
    result = Captain650(10000).run_goal_with_workers(
        "Design a public AI research lab", budget_credits=100,
        worker=worker)
    print({k: result[k] for k in
           ("accepted", "completed_tasks", "budget", "stopped_reason")})
