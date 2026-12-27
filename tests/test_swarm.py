import tempfile, unittest
from pathlib import Path
from swarm650.agents import generate_roster
from swarm650.ledger import Ledger, verify
from swarm650.orchestrator import Captain650
from swarm650.dashboard import render_dashboard

class TestSwarm(unittest.TestCase):
    def test_roster_is_10000_and_deterministic(self):
        a, b = generate_roster(10000), generate_roster(10000)
        self.assertEqual(len(a), 10000); self.assertEqual(a, b)
        self.assertEqual(len({x.id for x in a}), 10000)
        self.assertEqual(len({x.squad for x in a}), 100)

    def test_ledger_detects_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ledger.jsonl"
            led = Ledger(p); led.append("goal_received", {"goal": "x"})
            self.assertEqual(verify(p), (True, 1))
            p.write_text(p.read_text().replace('"x"', '"y"'))
            self.assertFalse(verify(p)[0])

    def test_captain_assigns_and_decides(self):
        with tempfile.TemporaryDirectory() as d:
            result = Captain650(10000, Path(d) / "l.jsonl").run_goal("Build in public")
            self.assertEqual(result["agents"], 10000)
            self.assertEqual(len(result["assignments"]), 8)
            self.assertTrue(result["accepted"])

    def test_dashboard_shows_roster_and_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            Captain650(10000, p).run_goal("Build in public")
            page = render_dashboard(10000, p)
            self.assertIn("10,000", page); self.assertIn("chain valid", page)

if __name__ == "__main__":
    unittest.main()
