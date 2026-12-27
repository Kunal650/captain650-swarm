"""v1.0: board dispatch via template + registry worker, and the
end-to-end example (propose -> vote -> close -> dispatch ->
reputation -> export) in a throwaway directory."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from swarm650.board import Board
from swarm650.cli import main
from swarm650.ledger import verify
from swarm650.registry import build_worker, load_registry, select_worker
from swarm650.reputation import reputation_report

ROOT = Path(__file__).resolve().parents[1]


def accepted_goal(board):
    goal = board.propose("Write a research brief on transparency",
                         proposer="example-proposer")
    for voter in ("example-alice", "example-bob", "example-carol"):
        board.vote(goal["id"], voter, "approve")
    board.close(goal["id"])
    return goal["id"]


class TemplateDispatchTest(unittest.TestCase):
    def test_dispatch_via_template_and_registry_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            board_path = Path(tmp) / "board.json"
            ledger_path = Path(tmp) / "ledger.jsonl"
            board = Board(board_path, ledger_path)
            gid = accepted_goal(board)
            registry = load_registry(ROOT / "registry" / "workers.json")
            selection = select_worker(registry, name="mock",
                                      budget_credits=100)
            goal = board.dispatch(
                gid, budget_credits=100,
                worker=build_worker(selection["selected"]),
                template_id="research-brief",
                templates_path=ROOT / "templates" / "tasks.json",
                worker_selection={"source": "registry",
                                  "selected": "mock"})
            self.assertEqual(goal["status"], "done")
            self.assertTrue(goal["result"]["accepted"])
            self.assertEqual(goal["result"]["template"]["id"],
                             "research-brief")
            self.assertEqual(goal["result"]["completed_tasks"], 5)
            self.assertLessEqual(
                goal["result"]["budget"]["spent_credits"], 100)
            events = [json.loads(line)["event"] for line in
                      ledger_path.read_text().splitlines() if line.strip()]
            # Dispatch, then template recorded before the run starts.
            self.assertLess(events.index("board_dispatched"),
                            events.index("template_instantiated"))
            self.assertLess(events.index("template_instantiated"),
                            events.index("worker_run_started"))
            self.assertEqual(events[-1], "board_status_changed")
            valid, _ = verify(ledger_path)
            self.assertTrue(valid)
            report = reputation_report(ledger_path)
            self.assertEqual(report["agents_with_track_record"], 5)

    def test_unknown_template_rejected_before_any_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            board_path = Path(tmp) / "board.json"
            ledger_path = Path(tmp) / "ledger.jsonl"
            board = Board(board_path, ledger_path)
            gid = accepted_goal(board)
            before = ledger_path.read_text()
            with self.assertRaises(ValueError):
                board.dispatch(
                    gid, template_id="no-such-template",
                    templates_path=ROOT / "templates" / "tasks.json")
            self.assertEqual(board.list()[0]["status"], "accepted")
            self.assertEqual(ledger_path.read_text(), before)

    def test_cli_dispatch_template_registry_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            board_path = str(Path(tmp) / "board.json")
            ledger_path = str(Path(tmp) / "ledger.jsonl")
            board = Board(board_path, ledger_path)
            gid = accepted_goal(board)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main([
                    "board", "dispatch", "--id", gid,
                    "--template", "research-brief",
                    "--registry-worker", "mock",
                    "--registry", str(ROOT / "registry" / "workers.json"),
                    "--templates",
                    str(ROOT / "templates" / "tasks.json"),
                    "--board", board_path, "--ledger", ledger_path])
            self.assertEqual(code, 0)
            goal = json.loads(out.getvalue())
            self.assertEqual(goal["status"], "done")
            self.assertEqual(goal["result"]["template"]["id"],
                             "research-brief")
            # Budget defaulted to the template's suggested credits.
            self.assertEqual(goal["result"]["budget"]["limit_credits"],
                             100)


class CliExitCodesTest(unittest.TestCase):
    """Exit codes promised in docs/API.md (v1.0)."""

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_verify_missing_or_malformed_ledger_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing.jsonl")
            code, out, _ = self.run_cli(["verify", "--ledger", missing])
            self.assertEqual(code, 1)
            self.assertFalse(json.loads(out)["valid"])
            bad = Path(tmp) / "bad.jsonl"
            bad.write_text('{"seq": 0}\n')
            code, out, _ = self.run_cli(["verify", "--ledger", str(bad)])
            self.assertEqual(code, 1)
            self.assertFalse(json.loads(out)["valid"])

    def test_validation_errors_exit_2(self):
        code, _, err = self.run_cli(["agents", "--count", "0"])
        self.assertEqual(code, 2)
        self.assertIn("error", json.loads(err))

    def test_dispatch_not_accepted_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            board_path = str(Path(tmp) / "board.json")
            ledger_path = str(Path(tmp) / "ledger.jsonl")
            board = Board(board_path, ledger_path)
            gid = accepted_goal(board)
            code, out, _ = self.run_cli([
                "board", "dispatch", "--id", gid, "--budget", "1",
                "--board", board_path, "--ledger", ledger_path])
            self.assertEqual(code, 2)
            goal = json.loads(out)
            self.assertEqual(goal["status"], "in_progress")
            self.assertFalse(goal["result"]["accepted"])


class EndToEndExampleTest(unittest.TestCase):
    def test_example_is_deterministic_and_self_contained(self):
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        outputs = []
        for _ in range(2):
            proc = subprocess.run(
                [sys.executable, str(ROOT / "examples" / "end_to_end.py")],
                capture_output=True, text=True, env=env, cwd=ROOT)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            outputs.append(proc.stdout)
        self.assertEqual(outputs[0], outputs[1])
        summary = json.loads(outputs[0][outputs[0].index("{"):])
        self.assertEqual(summary["status"], "done")
        self.assertEqual(summary["completed_tasks"], 5)
        self.assertTrue(summary["ledger_valid"])
        self.assertEqual(summary["agents_with_track_record"], 5)


if __name__ == "__main__":
    unittest.main()
