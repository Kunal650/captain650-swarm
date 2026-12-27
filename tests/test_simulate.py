"""v1.1 adversarial simulation + ledger tamper-evidence tests."""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from swarm650.cli import main as cli_main
from swarm650.ledger import GENESIS, Ledger, _hash, head_hash, verify, \
    verify_anchored
from swarm650.simulate import SCENARIO_NAMES, run_simulation

ROOT = Path(__file__).resolve().parents[1]


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class SimulationTests(unittest.TestCase):
    def test_all_scenarios_hold(self):
        report = run_simulation(agents=1000)
        self.assertEqual(report["format"],
                         "captain650-swarm-simulation/1")
        self.assertEqual(report["summary"],
                         {"total": len(SCENARIO_NAMES),
                          "held": len(SCENARIO_NAMES), "failed": 0})
        self.assertTrue(report["all_held"])
        for scenario in report["scenarios"]:
            self.assertTrue(scenario["held"], scenario["name"])
            self.assertIn("expected", scenario)
            self.assertIn("observed", scenario)

    def test_deterministic_for_a_seed(self):
        first = run_simulation(seed="test-seed", agents=1000)
        second = run_simulation(seed="test-seed", agents=1000)
        self.assertEqual(json.dumps(first, sort_keys=True),
                         json.dumps(second, sort_keys=True))

    def test_other_seeds_still_hold(self):
        for seed in ("alpha", "beta-650", "another seed"):
            report = run_simulation(seed=seed, agents=1000)
            self.assertTrue(report["all_held"], seed)

    def test_scenario_selection_and_validation(self):
        report = run_simulation(
            agents=1000,
            scenarios=["ledger_truncation", "worker_overcharge"])
        # Canonical order, not selection order.
        self.assertEqual([s["name"] for s in report["scenarios"]],
                         ["worker_overcharge", "ledger_truncation"])
        with self.assertRaises(ValueError):
            run_simulation(scenarios=["no-such-scenario"])
        with self.assertRaises(ValueError):
            run_simulation(seed="  ")
        with self.assertRaises(ValueError):
            run_simulation(agents=10)

    def test_public_board_and_ledger_untouched(self):
        ledger = ROOT / "transparency" / "ledger.jsonl"
        board = ROOT / "board" / "tasks.json"
        before = (_digest(ledger), _digest(board))
        run_simulation(agents=1000)
        self.assertEqual(before, (_digest(ledger), _digest(board)))

    def test_no_secret_echoed(self):
        report = run_simulation(agents=1000)
        text = json.dumps(report)
        self.assertNotIn("A" * 24, text)

    def test_cli_simulate_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                cli_main(["simulate", "--agents", "1000",
                          "--scenario", "vote_tie_rejects"]), 0)
            self.assertEqual(
                cli_main(["simulate", "--scenario", "nope"]), 2)
            self.assertEqual(
                cli_main(["simulate", "--agents", "10"]), 2)


class LedgerTamperTests(unittest.TestCase):
    def _ledger(self, tmp, entries=5):
        path = Path(tmp) / "ledger.jsonl"
        ledger = Ledger(path)
        for i in range(entries):
            ledger.append("test_entry", {"index": i, "note": "honest"})
        return path

    def _entries(self, path):
        return [json.loads(line)
                for line in Path(path).read_text().splitlines()
                if line.strip()]

    def _rewrite(self, path, entries):
        Path(path).write_text("".join(
            json.dumps(e, sort_keys=True) + "\n" for e in entries))

    def test_mid_chain_edit_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._ledger(tmp)
            entries = self._entries(path)
            entries[2]["data"]["note"] = "edited"
            self._rewrite(path, entries)
            self.assertEqual(verify(path), (False, 2))

    def test_reorder_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._ledger(tmp)
            entries = self._entries(path)
            entries[1], entries[3] = entries[3], entries[1]
            self._rewrite(path, entries)
            ok, _ = verify(path)
            self.assertFalse(ok)

    def test_deleted_middle_entry_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._ledger(tmp)
            entries = self._entries(path)
            del entries[2]
            self._rewrite(path, entries)
            ok, _ = verify(path)
            self.assertFalse(ok)

    def test_truncation_needs_anchor_and_anchor_catches_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._ledger(tmp)
            anchored_head, anchored_count = head_hash(path), 5
            self._rewrite(path, self._entries(path)[:4])
            # Honest limit: the chain alone cannot see its tail.
            self.assertEqual(verify(path), (True, 4))
            anchored = verify_anchored(
                path, expect_head=anchored_head,
                expect_entries=anchored_count)
            self.assertFalse(anchored["valid"])
            self.assertEqual(len(anchored["errors"]), 2)

    def test_rewrite_with_fresh_hashes_needs_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._ledger(tmp)
            anchored_head = head_hash(path)
            entries, prev = [], GENESIS
            for i, original in enumerate(self._entries(path)):
                data = dict(original["data"])
                if i == 2:
                    data["note"] = "rewritten"
                entry = {"seq": i, "event": original["event"],
                         "data": data, "prev": prev}
                entry["hash"] = _hash(prev, entry)
                entries.append(entry)
                prev = entry["hash"]
            self._rewrite(path, entries)
            # Self-consistent chain, different history.
            self.assertEqual(verify(path), (True, 5))
            anchored = verify_anchored(path,
                                       expect_head=anchored_head,
                                       expect_entries=5)
            self.assertFalse(anchored["valid"])
            self.assertEqual(len(anchored["errors"]), 1)

    def test_anchor_match_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._ledger(tmp)
            anchored = verify_anchored(path, expect_head=head_hash(path),
                                       expect_entries=5)
            self.assertTrue(anchored["valid"])
            self.assertEqual(anchored["errors"], [])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli_main(
                    ["verify", "--ledger", str(path),
                     "--expect-head", head_hash(path),
                     "--expect-entries", "5"]), 0)
                self.assertEqual(cli_main(
                    ["verify", "--ledger", str(path),
                     "--expect-entries", "4"]), 1)

    def test_cli_simulate_subprocess_json(self):
        proc = subprocess.run(
            [sys.executable, "-m", "swarm650", "simulate",
             "--agents", "1000", "--scenario", "ledger_reorder"],
            capture_output=True, text=True, cwd=ROOT,
            env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["all_held"])
        self.assertEqual(report["summary"]["total"], 1)


if __name__ == "__main__":
    unittest.main()
