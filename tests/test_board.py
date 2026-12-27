import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650.board import Board, QUORUM, goal_id, tally
from swarm650.cli import main
from swarm650.ledger import verify


def ledger_events(path):
    return [json.loads(line)["event"]
            for line in Path(path).read_text().splitlines() if line.strip()]


class BoardCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        root = Path(self.dir.name)
        self.board_path = root / "board" / "tasks.json"
        self.ledger_path = root / "ledger.jsonl"
        self.board = Board(self.board_path, self.ledger_path)

    def tearDown(self):
        self.dir.cleanup()

    def propose(self, title="Publish the dashboard on GitHub Pages"):
        return self.board.propose(title, "Captain650", "seed goal")


class TestBoard(BoardCase):
    def test_deterministic_id_and_proposal_is_logged(self):
        entry = self.propose()
        self.assertEqual(entry["id"],
                         goal_id(entry["title"], "Captain650"))
        self.assertEqual(entry["status"], "proposed")
        self.assertIn("board_goal_proposed",
                      ledger_events(self.ledger_path))
        self.assertTrue(verify(self.ledger_path)[0])
        with self.assertRaises(ValueError):  # same goal again
            self.propose()
        saved = json.loads(self.board_path.read_text())
        self.assertEqual(saved["goals"][0]["id"], entry["id"])
        self.assertIn("self-asserted", saved["rules"]["voter_identity"])

    def test_lifecycle_proposed_voting_accepted(self):
        gid = self.propose()["id"]
        self.board.vote(gid, "alice", "approve")
        self.assertEqual(self.board.list()[0]["status"], "voting")
        self.board.vote(gid, "bob", "approve")
        self.board.vote(gid, "carol", "reject")
        closed = self.board.close(gid)
        self.assertEqual(closed["status"], "accepted")
        self.assertEqual(closed["tally"]["approve"], 2)
        events = ledger_events(self.ledger_path)
        for expected in ("board_vote_cast", "board_voting_closed",
                         "board_status_changed"):
            self.assertIn(expected, events)

    def test_double_vote_rejected(self):
        gid = self.propose()["id"]
        self.board.vote(gid, "alice", "approve")
        with self.assertRaises(ValueError):
            self.board.vote(gid, "alice", "reject")
        self.assertEqual(tally(self.board.list()[0])["total"], 1)

    def test_quorum_and_tie_rules(self):
        gid = self.propose()["id"]
        self.board.vote(gid, "alice", "approve")
        with self.assertRaises(ValueError):  # below quorum
            self.board.close(gid)
        self.board.vote(gid, "bob", "reject")
        self.board.vote(gid, "carol", "approve")
        self.board.vote(gid, "dave", "reject")  # 2-2 tie
        self.assertGreaterEqual(4, QUORUM)
        self.assertEqual(self.board.close(gid)["status"], "rejected")
        with self.assertRaises(ValueError):  # voting is closed
            self.board.vote(gid, "erin", "approve")

    def test_dispatch_requires_accepted_and_links_result(self):
        gid = self.propose()["id"]
        with self.assertRaises(ValueError):
            self.board.dispatch(gid, agents=1000)
        for voter in ("alice", "bob", "carol"):
            self.board.vote(gid, voter, "approve")
        self.board.close(gid)
        done = self.board.dispatch(gid, budget_credits=1000, agents=1000)
        self.assertEqual(done["status"], "done")
        self.assertTrue(done["result"]["accepted"])
        self.assertEqual(done["result"]["completed_tasks"],
                         done["result"]["planned_tasks"])
        events = ledger_events(self.ledger_path)
        for expected in ("board_dispatched", "board_result_linked",
                         "worker_run_started", "result_packet", "decision"):
            self.assertIn(expected, events)
        self.assertTrue(verify(self.ledger_path)[0])
        saved = json.loads(self.board_path.read_text())
        self.assertEqual(saved["goals"][0]["result"]["worker"], "mock")

    def test_dispatch_over_budget_stays_in_progress(self):
        gid = self.propose()["id"]
        for voter in ("alice", "bob", "carol"):
            self.board.vote(gid, voter, "approve")
        self.board.close(gid)
        entry = self.board.dispatch(gid, budget_credits=1, agents=1000)
        self.assertEqual(entry["status"], "in_progress")
        self.assertFalse(entry["result"]["accepted"])
        self.assertEqual(entry["result"]["stopped_reason"],
                         "budget_exceeded")

    def test_cli_propose_vote_list_and_error_exit(self):
        base = ["--board", str(self.board_path),
                "--ledger", str(self.ledger_path)]
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["board", "propose", "--title", "Audit guide",
                       "--proposer", "Captain650"] + base)
        self.assertEqual(rc, 0)
        gid = json.loads(out.getvalue())["id"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["board", "vote", "--id", gid,
                                   "--voter", "alice",
                                   "--choice", "approve"] + base), 0)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["board", "list"] + base), 0)
        goals = json.loads(out.getvalue())["goals"]
        self.assertEqual(goals[0]["tally"]["approve"], 1)
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["board", "vote", "--id", gid,
                                   "--voter", "alice",
                                   "--choice", "reject"] + base), 2)


    def test_note_marks_progress_without_faking_votes(self):
        gid = self.propose()["id"]
        self.board.vote(gid, "Captain650", "approve")  # below quorum
        noted = self.board.note(
            gid, "Captain650",
            "Shipped in v0.6; goal stays voting until quorum is met.")
        self.assertEqual(noted["status"], "voting")  # unchanged
        self.assertEqual(noted["tally"]["total"], 1)  # no fake votes
        self.assertEqual(len(noted["notes"]), 1)
        self.assertIn("board_note_added", ledger_events(self.ledger_path))
        saved = json.loads(self.board_path.read_text())
        self.assertEqual(saved["goals"][0]["notes"][0]["by"],
                         "Captain650")
        with self.assertRaises(ValueError):
            self.board.note(gid, "Captain650", "   ")
        with self.assertRaises(ValueError):
            self.board.note("G-nope", "Captain650", "hello")


if __name__ == "__main__":
    unittest.main()
