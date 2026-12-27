import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from swarm650.cli import main
from swarm650.ledger import verify
from swarm650.orchestrator import Captain650, TASK_PLAN
from swarm650.workers import (Budget, CallableWorkerAdapter, MockWorker,
                              ResultPacket, TaskPacket)


def make_task(**overrides):
    fields = dict(task_id="T01", goal="Build in public", title="Plan it",
                  role="planner", agent_id="A00001", budget_credits=100)
    fields.update(overrides)
    return TaskPacket(**fields)


def ledger_entries(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()
            if line.strip()]


class TestWorkers(unittest.TestCase):
    def test_mock_worker_is_deterministic(self):
        worker, task = MockWorker(), make_task()
        first, second = worker.run(task), worker.run(task)
        self.assertEqual(first, second)
        self.assertEqual(first.hash, second.hash)
        self.assertEqual(first.cost_credits, worker.estimate_cost(task))
        self.assertTrue(5 <= first.cost_credits <= 15)
        other = worker.run(make_task(goal="A different goal"))
        self.assertNotEqual(first.hash, other.hash)

    def test_budget_is_a_hard_cap(self):
        budget = Budget(10)
        self.assertTrue(budget.can_afford(10))
        self.assertFalse(budget.can_afford(11))
        budget.charge(10)
        self.assertEqual(budget.remaining_credits, 0)
        with self.assertRaises(ValueError):
            budget.charge(1)

    def test_run_stops_before_spending_over_budget(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            result = Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=1)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["completed_tasks"], 0)
            self.assertEqual(result["stopped_reason"], "budget_exceeded")
            self.assertEqual(result["budget"]["spent_credits"], 0)
            events = [e["event"] for e in ledger_entries(p)]
            self.assertIn("budget_exceeded", events)
            self.assertNotIn("result_packet", events)
            self.assertEqual(verify(p)[0], True)

    def test_packets_are_hashed_into_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            result = Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=1000)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["completed_tasks"], len(TASK_PLAN))
            self.assertLessEqual(result["budget"]["spent_credits"], 1000)
            self.assertEqual(
                result["budget"]["spent_credits"],
                sum(r["cost_credits"] for r in result["results"]))
            entries = ledger_entries(p)
            # Budget and worker are logged before any task runs.
            self.assertEqual(entries[0]["event"], "worker_run_started")
            self.assertEqual(
                entries[0]["data"]["budget"]["limit_credits"], 1000)
            task_packets = [e for e in entries if e["event"] == "task_packet"]
            result_packets = [e for e in entries
                              if e["event"] == "result_packet"]
            self.assertEqual(len(task_packets), len(TASK_PLAN))
            self.assertEqual(len(result_packets), len(TASK_PLAN))
            for entry in task_packets:
                packet = TaskPacket(
                    **{**entry["data"]["packet"],
                       "constraints": tuple(
                           entry["data"]["packet"]["constraints"])})
                self.assertEqual(entry["data"]["packet_hash"], packet.hash)
            for entry in result_packets:
                packet = ResultPacket(
                    **{**entry["data"]["packet"],
                       "evidence": tuple(entry["data"]["packet"]["evidence"])})
                self.assertEqual(entry["data"]["packet_hash"], packet.hash)
            self.assertTrue(verify(p)[0])

    def test_workers_cannot_approve_their_own_work(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            result = Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=1000)
            worker_ids = {r["agent_id"] for r in result["results"]}
            self.assertTrue(worker_ids.isdisjoint(result["voter_ids"]))
            self.assertGreater(result["approvals"], result["voters"] // 2)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["decided_by"], "Captain650")

    def test_callable_adapter_plugs_in_and_overcharge_is_rejected(self):
        adapter = CallableWorkerAdapter(
            name="fake-model",
            fn=lambda task: (f"did {task.title}", ["evidence"], 3),
            estimate=lambda task: 3)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            result = Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=100, worker=adapter)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["worker"], "fake-model")
            self.assertEqual(result["budget"]["spent_credits"],
                             3 * len(TASK_PLAN))

        greedy = CallableWorkerAdapter(
            name="greedy-model",
            fn=lambda task: ("done", [], 9999),
            estimate=lambda task: 1)  # estimate lies; actual cost blows cap
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            result = Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=100, worker=greedy)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["completed_tasks"], 0)
            self.assertEqual(result["budget"]["spent_credits"], 0)
            self.assertIn("budget_exceeded",
                          [e["event"] for e in ledger_entries(p)])

    def test_cli_work_command(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d) / "l.jsonl")
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["work", "--goal", "Build in public",
                             "--budget", "1000", "--ledger", p])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out.getvalue())["accepted"])
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["work", "--goal", "Build in public",
                             "--budget", "1", "--ledger", p])
            self.assertEqual(code, 2)  # budget cap stopped the run
            self.assertEqual(json.loads(out.getvalue())["stopped_reason"],
                             "budget_exceeded")


if __name__ == "__main__":
    unittest.main()
