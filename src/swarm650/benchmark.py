"""Scale proof: honest, repeatable benchmarks (v0.8).

``python3 -m swarm650 benchmark`` measures the four hot paths of the
swarm at their advertised scale and prints machine-readable JSON:

1. roster generation — the full 10,000-agent deterministic roster;
2. ledger verification — the public ledger, plus a synthetic
   hash-chained ledger (default 1,000 entries) built in a temp
   directory, so throughput is measured on more than a handful of
   entries;
3. worker dispatch — 1,000 deterministic mock tasks under a hard
   budget cap, each task/result packet hashed and appended to a
   throwaway hash-chained ledger exactly as the orchestrator does;
4. reputation replay — earned scores recomputed from ledger history
   (the public ledger, and the 1,000-outcome dispatch ledger above)
   and applied to the full roster.

Honest scope: the *work* is deterministic (same counts, same roster
hash, same credits spent on every run), but the *timings* are one
machine's wall clock and will vary — by CPU, Python version, and
whatever else the machine is doing. Nothing here calls a model, the
network, or an API key; the mock worker is a dry run. Benchmarks
never write to the public ledger: synthetic ledgers live in a
temporary directory and are deleted afterwards.
"""
import hashlib
import json
import os
import platform
import tempfile
import time
from pathlib import Path

from . import __version__
from .agents import ROLES, generate_roster
from .ledger import Ledger, verify
from .reputation import apply_reputation, earned_scores, load_entries
from .workers import Budget, MockWorker, TaskPacket

BENCHMARK_FORMAT = "captain650-swarm-benchmark/1"


def _timed(fn):
    start = time.perf_counter()
    result = fn()
    return result, time.perf_counter() - start


def _rate(count, seconds):
    return round(count / seconds, 1) if seconds > 0 else None


def _roster_benchmark(agents):
    roster, seconds = _timed(lambda: generate_roster(agents))
    digest = hashlib.sha256(json.dumps(
        [a.to_dict() for a in roster], sort_keys=True).encode()).hexdigest()
    return roster, {
        "name": "roster_generation",
        "agents": len(roster),
        "squads": len({a.squad for a in roster}),
        "roles": len(ROLES),
        "roster_sha256": digest,
        "seconds": round(seconds, 6),
        "agents_per_second": _rate(len(roster), seconds),
    }


def _ledger_benchmark(ledger_path, synthetic_entries):
    public = {"path": str(ledger_path), "exists": Path(ledger_path).exists()}
    if public["exists"]:
        (valid, count), seconds = _timed(lambda: verify(ledger_path))
        public.update({"valid": valid, "entries": count,
                       "seconds": round(seconds, 6),
                       "entries_per_second": _rate(count, seconds)})
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "synthetic-ledger.jsonl"
        ledger = Ledger(path)
        for i in range(synthetic_entries):
            ledger.append("benchmark_entry", {"index": i})
        (valid, count), seconds = _timed(lambda: verify(path))
    return {
        "name": "ledger_verification",
        "public_ledger": public,
        "synthetic_ledger": {
            "entries": count,
            "valid": valid,
            "seconds": round(seconds, 6),
            "entries_per_second": _rate(count, seconds),
            "note": "synthetic hash-chained ledger built in a temp "
                    "directory for this measurement, then deleted; "
                    "build time is not included",
        },
    }


def _dispatch_benchmark(roster, tasks):
    """1,000 mock tasks under a hard cap, packets hashed into a
    throwaway ledger. Returns (report, dispatch_ledger_entries)."""
    worker = MockWorker()
    # Mock costs are 5..15 credits; 15/task is a cap that always fits,
    # so a completed run proves dispatch throughput, not budget luck.
    budget = Budget(tasks * 15)
    by_role = {role: [a for a in roster if a.role == role]
               for role in ROLES}
    tmp = tempfile.TemporaryDirectory()
    ledger = Ledger(Path(tmp.name) / "dispatch-ledger.jsonl")

    def run():
        completed = 0
        ledger.append("worker_run_started", {
            "goal": "benchmark", "worker": worker.name,
            "planned_tasks": tasks, "budget": budget.to_dict()})
        for i in range(tasks):
            role = ROLES[i % len(ROLES)]
            pool = by_role[role]
            agent = pool[(i // len(ROLES)) % len(pool)]
            task = TaskPacket(
                task_id=f"B{i + 1:05d}", goal="benchmark",
                title=f"Benchmark task {i + 1}", role=role,
                agent_id=agent.id,
                budget_credits=budget.remaining_credits)
            estimate = worker.estimate_cost(task)
            if not budget.can_afford(estimate):
                break
            ledger.append("task_packet", {
                "packet_hash": task.hash, "packet": task.to_dict(),
                "estimated_cost_credits": estimate})
            result = worker.run(task)
            if not budget.can_afford(result.cost_credits):
                break
            budget.charge(result.cost_credits)
            ledger.append("result_packet", {
                "packet_hash": result.hash, "packet": result.to_dict(),
                "budget": budget.to_dict()})
            completed += 1
        ledger.append("decision", {
            "accepted": completed == tasks,
            "completed_tasks": completed, "planned_tasks": tasks,
            "decided_by": "Captain650", "benchmark": True})
        return completed

    completed, seconds = _timed(run)
    entries = load_entries(ledger.path)
    tmp.cleanup()
    report = {
        "name": "worker_dispatch",
        "worker": worker.name,
        "planned_tasks": tasks,
        "completed_tasks": completed,
        "budget_credits": budget.limit_credits,
        "spent_credits": budget.spent_credits,
        "ledger_entries_written": len(entries),
        "seconds": round(seconds, 6),
        "tasks_per_second": _rate(completed, seconds),
        "note": "deterministic mock worker (no model, no network); "
                "task/result packets hashed and appended to a "
                "throwaway hash-chained ledger, then deleted",
    }
    return report, entries


def _reputation_benchmark(roster, ledger_path, dispatch_entries):
    def replay(entries):
        scores = earned_scores(entries)
        effective = apply_reputation(roster, entries)
        return scores, effective

    public_entries = load_entries(ledger_path)
    (public_scores, _), public_seconds = _timed(
        lambda: replay(public_entries))
    (dispatch_scores, _), dispatch_seconds = _timed(
        lambda: replay(dispatch_entries))
    return {
        "name": "reputation_replay",
        "agents": len(roster),
        "public_ledger": {
            "entries": len(public_entries),
            "agents_with_track_record": len(public_scores),
            "seconds": round(public_seconds, 6),
        },
        "dispatch_ledger": {
            "entries": len(dispatch_entries),
            "agents_with_track_record": len(dispatch_scores),
            "seconds": round(dispatch_seconds, 6),
            "entries_per_second": _rate(len(dispatch_entries),
                                        dispatch_seconds),
            "note": "the synthetic dispatch ledger above: earned "
                    "scores recomputed and applied to the full roster",
        },
    }


def run_benchmark(agents=10000, tasks=1000, ledger_entries=1000,
                  ledger_path="transparency/ledger.jsonl") -> dict:
    """Run all benchmarks; deterministic work, honest timings."""
    if agents <= 0 or tasks <= 0 or ledger_entries <= 0:
        raise ValueError("agents, tasks and ledger_entries must be "
                         "positive")
    roster, roster_report = _roster_benchmark(agents)
    ledger_report = _ledger_benchmark(ledger_path, ledger_entries)
    dispatch_report, dispatch_entries = _dispatch_benchmark(roster, tasks)
    reputation_report = _reputation_benchmark(
        roster, ledger_path, dispatch_entries)
    return {
        "format": BENCHMARK_FORMAT,
        "version": __version__,
        "machine": {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
        },
        "parameters": {"agents": agents, "tasks": tasks,
                       "ledger_entries": ledger_entries,
                       "ledger": str(ledger_path)},
        "benchmarks": [roster_report, ledger_report, dispatch_report,
                       reputation_report],
        "note": "Work is deterministic (counts, roster hash and credits "
                "spent are identical every run); seconds are this "
                "machine's wall clock and will vary. No model, network "
                "or API key is involved, and the public ledger is "
                "never written to.",
    }
