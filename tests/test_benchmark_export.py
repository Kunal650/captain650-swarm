import csv
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650.agents import generate_roster
from swarm650.benchmark import run_benchmark
from swarm650.board import Board
from swarm650.cli import main
from swarm650.export import (assert_no_secret_fields, build_export,
                             write_export)
from swarm650.ledger import Ledger


def small_benchmark(ledger_path):
    return run_benchmark(agents=200, tasks=50, ledger_entries=100,
                         ledger_path=ledger_path)


def by_name(report):
    return {b["name"]: b for b in report["benchmarks"]}


class TestBenchmark(unittest.TestCase):
    def test_structure_and_counts(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = Path(d) / "ledger.jsonl"
            led = Ledger(ledger)
            led.append("worker_run_started", {"goal": "g"})
            led.append("result_packet", {"packet": {"agent_id": "A00001"}})
            led.append("decision", {"accepted": True})
            report = small_benchmark(ledger)
            bench = by_name(report)
            self.assertEqual(
                set(bench),
                {"roster_generation", "ledger_verification",
                 "worker_dispatch", "reputation_replay"})
            roster = bench["roster_generation"]
            self.assertEqual(roster["agents"], 200)
            self.assertEqual(roster["squads"], 2)
            expected = hashlib.sha256(json.dumps(
                [a.to_dict() for a in generate_roster(200)],
                sort_keys=True).encode()).hexdigest()
            self.assertEqual(roster["roster_sha256"], expected)
            ledger_b = bench["ledger_verification"]
            self.assertTrue(ledger_b["public_ledger"]["valid"])
            self.assertEqual(ledger_b["public_ledger"]["entries"], 3)
            self.assertTrue(ledger_b["synthetic_ledger"]["valid"])
            self.assertEqual(ledger_b["synthetic_ledger"]["entries"], 100)
            dispatch = bench["worker_dispatch"]
            self.assertEqual(dispatch["completed_tasks"], 50)
            self.assertLessEqual(dispatch["spent_credits"],
                                 dispatch["budget_credits"])
            self.assertEqual(dispatch["ledger_entries_written"], 102)
            reputation = bench["reputation_replay"]
            self.assertEqual(
                reputation["public_ledger"]["agents_with_track_record"], 1)
            self.assertEqual(
                reputation["dispatch_ledger"]["agents_with_track_record"],
                50)
            for b in report["benchmarks"]:
                if "seconds" in b:
                    self.assertGreaterEqual(b["seconds"], 0)

    def test_work_is_deterministic_timings_aside(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = Path(d) / "missing.jsonl"
            first = by_name(small_benchmark(ledger))
            second = by_name(small_benchmark(ledger))
            for name in first:
                for key in ("agents", "roster_sha256", "completed_tasks",
                            "spent_credits", "budget_credits"):
                    if key in first[name]:
                        self.assertEqual(first[name][key],
                                         second[name][key], (name, key))
            self.assertFalse(
                first["ledger_verification"]["public_ledger"]["exists"])
            # Benchmarking never creates or writes the public ledger.
            self.assertFalse(ledger.exists())

    def test_invalid_parameters_rejected(self):
        for kwargs in ({"agents": 0}, {"tasks": 0},
                       {"ledger_entries": -1}):
            with self.assertRaises(ValueError):
                run_benchmark(**kwargs)

    def test_cli_benchmark_prints_json(self):
        with tempfile.TemporaryDirectory() as d:
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["benchmark", "--agents", "200",
                             "--tasks", "20", "--ledger-entries", "50",
                             "--ledger", str(Path(d) / "l.jsonl")])
            self.assertEqual(code, 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["parameters"]["tasks"], 20)
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["benchmark", "--tasks", "0"])
            self.assertEqual(code, 2)
            self.assertIn("error", json.loads(err.getvalue()))


def make_board_and_ledger(d):
    board_path = Path(d) / "tasks.json"
    ledger_path = Path(d) / "ledger.jsonl"
    board = Board(board_path, ledger_path)
    goal = board.propose("Ship the thing", "alice", "desc")
    board.vote(goal["id"], "alice", "approve")
    board.vote(goal["id"], "bob", "reject")
    led = Ledger(ledger_path)
    led.append("worker_run_started", {"goal": "g"})
    led.append("result_packet", {"packet": {"agent_id": "A00001"}})
    led.append("decision", {"accepted": True})
    return board_path, ledger_path, goal["id"]


class TestExport(unittest.TestCase):
    def test_export_contents(self):
        with tempfile.TemporaryDirectory() as d:
            board_path, ledger_path, gid = make_board_and_ledger(d)
            export = build_export(agents=200, ledger_path=ledger_path,
                                  board_path=board_path)
            self.assertEqual(export["roster"]["agents"], 200)
            self.assertEqual(export["roster"]["squads"], 2)
            self.assertEqual(len(export["roster"]["squad_summary"]), 2)
            self.assertEqual(len(export["roster"]["role_summary"]), 10)
            leaders = export["roster"]["reputation_leaders"]
            self.assertEqual(leaders[0]["agent"], "A00001")
            self.assertEqual(leaders[0]["earned_score"], 92)
            goals = export["board"]["goals"]
            self.assertEqual([g["id"] for g in goals], [gid])
            self.assertEqual(goals[0]["tally"]["approve"], 1)
            self.assertEqual(goals[0]["tally"]["reject"], 1)
            self.assertEqual(
                goals[0]["tally"]["self_asserted"]["total"], 2)
            self.assertTrue(export["ledger"]["valid"])
            self.assertEqual(export["ledger"]["event_counts"]
                             ["board_vote_cast"], 2)
            self.assertIsNotNone(export["ledger"]["head"])

    def test_write_export_files_and_determinism(self):
        with tempfile.TemporaryDirectory() as d:
            board_path, ledger_path, _ = make_board_and_ledger(d)
            out1, out2 = Path(d) / "e1", Path(d) / "e2"
            summary = write_export(out1, agents=200,
                                   ledger_path=ledger_path,
                                   board_path=board_path)
            write_export(out2, agents=200, ledger_path=ledger_path,
                         board_path=board_path)
            self.assertEqual(summary["files"],
                             ["board_goals.csv", "export.json",
                              "ledger_events.csv",
                              "reputation_leaders.csv",
                              "roster_roles.csv", "roster_squads.csv"])
            for name in summary["files"]:
                self.assertEqual((out1 / name).read_bytes(),
                                 (out2 / name).read_bytes(), name)
            with (out1 / "board_goals.csv").open(newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["approve"], "1")
            with (out1 / "roster_squads.csv").open(newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual([r["squad"] for r in rows], ["0", "1"])
            json.loads((out1 / "export.json").read_text())

    def test_secret_shaped_fields_refused(self):
        for bad in ({"api_key": "x"}, {"nested": [{"password": "x"}]},
                    {"deep": {"auth_token": "x"}}):
            with self.assertRaises(ValueError):
                assert_no_secret_fields(bad)
        assert_no_secret_fields({"agent": "A00001", "score": 92})

    def test_export_of_real_shape_has_no_secret_fields(self):
        with tempfile.TemporaryDirectory() as d:
            board_path, ledger_path, _ = make_board_and_ledger(d)
            export = build_export(agents=200, ledger_path=ledger_path,
                                  board_path=board_path)
            assert_no_secret_fields(export)  # must not raise
            text = json.dumps(export).lower()
            for marker in ('"api_key"', '"password"', '"credential"',
                           '"private_key"'):
                self.assertNotIn(marker, text)

    def test_cli_export(self):
        with tempfile.TemporaryDirectory() as d:
            board_path, ledger_path, _ = make_board_and_ledger(d)
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["export", "--out", str(Path(d) / "exp"),
                             "--agents", "200",
                             "--ledger", str(ledger_path),
                             "--board", str(board_path)])
            self.assertEqual(code, 0)
            summary = json.loads(out.getvalue())
            self.assertEqual(summary["board_goals"], 1)
            self.assertTrue(summary["ledger_valid"])


if __name__ == "__main__":
    unittest.main()
