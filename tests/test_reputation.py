import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from swarm650.agents import generate_roster
from swarm650.cli import main
from swarm650.ledger import Ledger, verify
from swarm650.orchestrator import Captain650
from swarm650.reputation import (apply_reputation, earned_score,
                                 earned_scores, load_entries,
                                 outcome_counts)


def counts(a=0, c=0, b=0):
    return {"accepted": a, "completed_not_accepted": c,
            "rejected_over_cap": b}


class TestReputation(unittest.TestCase):
    def test_formula_documented_values(self):
        self.assertEqual(earned_score(counts(a=1)), 92)
        self.assertEqual(earned_score(counts(a=8)), 100)
        self.assertEqual(earned_score(counts(c=1)), 10)
        self.assertEqual(earned_score(counts(b=1)), 8)
        self.assertEqual(earned_score(counts(a=1, c=1)), 52)
        with self.assertRaises(ValueError):
            earned_score(counts())

    def test_replay_from_ledger_events(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            led = Ledger(p)
            led.append("worker_run_started", {"goal": "g"})
            for aid in ("A00001", "A00002"):
                led.append("result_packet",
                           {"packet": {"agent_id": aid}})
            led.append("decision", {"accepted": True})
            # Second run: one result, then a rejected over-cap result,
            # then a not-started budget stop (must not count), then a
            # decision that does not accept the run.
            led.append("worker_run_started", {"goal": "g2"})
            led.append("result_packet", {"packet": {"agent_id": "A00001"}})
            led.append("budget_exceeded",
                       {"agent": "A00003", "result_packet_hash": "x"})
            led.append("budget_exceeded",
                       {"agent": "A00004", "estimated_cost_credits": 99})
            led.append("decision", {"accepted": False})
            entries = load_entries(p)
            got = outcome_counts(entries)
            self.assertEqual(got["A00001"],
                             counts(a=1, c=1))
            self.assertEqual(got["A00002"], counts(a=1))
            self.assertEqual(got["A00003"], counts(b=1))
            self.assertNotIn("A00004", got)  # never started: no blame
            scores = earned_scores(entries)
            self.assertEqual(scores["A00001"]["score"], 52)
            self.assertTrue(verify(p)[0])

    def test_pending_results_count_for_nothing_until_decided(self):
        entries = [
            {"event": "worker_run_started", "data": {}},
            {"event": "result_packet",
             "data": {"packet": {"agent_id": "A00001"}}},
        ]
        self.assertEqual(outcome_counts(entries), {})

    def test_earned_replaces_seeded_only_with_track_record(self):
        roster = generate_roster(100)
        entries = [
            {"event": "worker_run_started", "data": {}},
            {"event": "result_packet",
             "data": {"packet": {"agent_id": roster[0].id}}},
            {"event": "decision", "data": {"accepted": True}},
        ]
        applied = apply_reputation(roster, entries)
        self.assertEqual(applied[0].reputation, 92)
        self.assertEqual(applied[1].reputation, roster[1].reputation)

    def test_captain_picks_by_earned_reputation(self):
        # Seed a ledger where a low-seeded planner earned a perfect
        # record; Captain650 must then pick that agent for planning.
        roster = generate_roster(10000)
        planners = [a for a in roster if a.role == "planner"]
        underdog = min(planners, key=lambda a: a.reputation)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            led = Ledger(p)
            for _ in range(8):  # 8 accepted results -> earned 100
                led.append("worker_run_started", {"goal": "g"})
                led.append("result_packet",
                           {"packet": {"agent_id": underdog.id}})
                led.append("decision", {"accepted": True})
            captain = Captain650(10000, p)
            picked = next(a for a in captain.roster
                          if a.id == underdog.id)
            self.assertEqual(picked.reputation, 100)
            result = captain.run_goal("Build in public")
            planner = next(a for a in result["assignments"]
                           if a["role"] == "planner")
            # Ties at 100 break by roster order; underdog must be at
            # the top score, so the pick's score is 100 either way.
            top = max(a.reputation for a in captain.roster
                      if a.role == "planner")
            self.assertEqual(top, 100)
            self.assertIn(planner["agent"],
                          {a.id for a in captain.roster
                           if a.role == "planner"
                           and a.reputation == 100})

    def test_cli_reputation_command(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=1000)
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["reputation", "--ledger", str(p),
                             "--top", "3"])
            self.assertEqual(code, 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["agents_with_track_record"], 8)
            self.assertEqual(len(report["top_earned"]), 3)
            self.assertTrue(all(r["earned_score"] == 92
                                for r in report["top_earned"]))


if __name__ == "__main__":
    unittest.main()
