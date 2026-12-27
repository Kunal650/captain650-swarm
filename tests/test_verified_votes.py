import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650.board import (Board, MAX_OPEN_GOALS_PER_PROPOSER, tally)
from swarm650.cli import main
from swarm650.ledger import verify

SHA = "0123456789abcdef0123456789abcdef01234567"


def ledger_entries(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()
            if line.strip()]


class VerifiedVoteCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        root = Path(self.dir.name)
        self.board_path = root / "board" / "tasks.json"
        self.ledger_path = root / "ledger.jsonl"
        self.board = Board(self.board_path, self.ledger_path)
        self.gid = self.board.propose(
            "Bind voter IDs to verified GitHub usernames",
            "Captain650")["id"]

    def tearDown(self):
        self.dir.cleanup()

    def record(self, **overrides):
        rec = {"author": "octocat", "pr_number": 12,
               "goal_id": self.gid, "choice": "approve",
               "head_sha": SHA, "repo": "Kunal650/captain650-swarm"}
        rec.update(overrides)
        return rec


class TestVerifiedVotes(VerifiedVoteCase):
    def test_import_binds_vote_to_github_username(self):
        entry = self.board.import_verified_vote(self.record())
        vote = entry["votes"][0]
        self.assertEqual(vote["voter"], "octocat")
        self.assertEqual(vote["identity"], "github-verified")
        self.assertEqual(vote["github"]["pr_number"], 12)
        self.assertEqual(vote["github"]["head_sha"], SHA)
        self.assertEqual(entry["status"], "voting")
        events = [e for e in ledger_entries(self.ledger_path)
                  if e["event"] == "board_vote_cast"]
        self.assertEqual(events[0]["data"]["voter_identity"],
                         "github-verified")
        self.assertEqual(events[0]["data"]["github"]["login"], "octocat")
        self.assertTrue(verify(self.ledger_path)[0])

    def test_tally_reports_verified_and_self_asserted_separately(self):
        self.board.vote(self.gid, "Captain650", "approve")
        self.board.import_verified_vote(self.record())
        self.board.import_verified_vote(self.record(
            author="hubot", pr_number=13, choice="reject"))
        t = tally(self.board.list()[0])
        self.assertEqual((t["approve"], t["reject"], t["total"]), (2, 1, 3))
        self.assertEqual(t["verified"],
                         {"approve": 1, "reject": 1, "total": 2})
        self.assertEqual(t["self_asserted"],
                         {"approve": 1, "reject": 0, "total": 1})
        self.assertTrue(t["quorum_met"])
        # Legacy votes without an identity field count as self-asserted.
        legacy = {"votes": [{"voter": "old", "choice": "approve"}]}
        self.assertEqual(tally(legacy)["self_asserted"]["total"], 1)
        self.assertEqual(tally(legacy)["verified"]["total"], 0)

    def test_double_vote_across_identity_types_rejected(self):
        self.board.vote(self.gid, "OctoCat", "approve")  # self-asserted
        with self.assertRaises(ValueError):  # same person, verified
            self.board.import_verified_vote(self.record())
        other = self.board.propose("Another goal entirely", "Captain650")
        self.board.import_verified_vote(
            self.record(goal_id=other["id"], pr_number=21))
        with self.assertRaises(ValueError):  # verified, then typed ID
            self.board.vote(other["id"], "octocat", "reject")
        with self.assertRaises(ValueError):  # case-insensitive typed ID
            self.board.vote(other["id"], "OCTOCAT", "reject")

    def test_mismatched_records_rejected(self):
        bad = [
            self.record(repo="someone/else"),          # wrong repo
            self.record(voter="mallory"),              # not the author
            self.record(author="-bad-login-"),         # invalid username
            self.record(author="bad--login"),          # double hyphen
            self.record(author="x" * 40),              # too long
            self.record(pr_number=0),
            self.record(pr_number="12"),
            self.record(pr_number=True),
            self.record(head_sha="abc123"),            # not a full SHA
            self.record(head_sha="z" * 40),            # not hex
            self.record(choice="maybe"),
            self.record(goal_id="G-nope"),
            {"author": "octocat"},                     # missing fields
            "not a dict",
        ]
        for rec in bad:
            with self.assertRaises(ValueError, msg=repr(rec)):
                self.board.import_verified_vote(rec)
        self.assertEqual(tally(self.board.list()[0])["total"], 0)

    def test_same_pr_cannot_import_twice(self):
        self.board.import_verified_vote(self.record())
        other = self.board.propose("Second goal for PR reuse", "Captain650")
        with self.assertRaises(ValueError):  # same PR, different goal
            self.board.import_verified_vote(self.record(
                author="hubot", goal_id=other["id"]))

    def test_verified_vote_on_closed_goal_rejected(self):
        for voter in ("alice", "bob", "carol"):
            self.board.vote(self.gid, voter, "approve")
        self.board.close(self.gid)
        with self.assertRaises(ValueError):
            self.board.import_verified_vote(self.record())

    def test_cli_import_vote_from_record_file(self):
        record_path = Path(self.dir.name) / "pr.json"
        record_path.write_text(json.dumps(self.record()))
        base = ["--board", str(self.board_path),
                "--ledger", str(self.ledger_path)]
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["board", "import-vote",
                       "--record", str(record_path)] + base)
        self.assertEqual(rc, 0)
        entry = json.loads(out.getvalue())
        self.assertEqual(entry["tally"]["verified"]["total"], 1)
        # Re-importing the same record fails loudly with exit 2.
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["board", "import-vote",
                                   "--record", str(record_path)] + base), 2)
        record_path.write_text("{not json")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["board", "import-vote",
                                   "--record", str(record_path)] + base), 2)


class TestBoardModeration(VerifiedVoteCase):
    def test_title_and_description_length_limits(self):
        with self.assertRaises(ValueError):
            self.board.propose("ab", "alice")               # too short
        with self.assertRaises(ValueError):
            self.board.propose("x" * 121, "alice")          # too long
        with self.assertRaises(ValueError):
            self.board.propose("A fine title", "alice", "y" * 2001)
        ok = self.board.propose("x" * 120, "alice", "y" * 2000)
        self.assertEqual(ok["status"], "proposed")

    def test_duplicate_open_goal_rejected_for_any_proposer(self):
        with self.assertRaises(ValueError) as ctx:
            self.board.propose(
                "bind voter ids to verified github usernames!", "alice")
        self.assertIn(self.gid, str(ctx.exception))
        # Once the original is closed out, the title may be re-proposed.
        for voter in ("alice", "bob", "carol"):
            self.board.vote(self.gid, voter, "reject")
        self.board.close(self.gid)
        again = self.board.propose(
            "Bind voter IDs to verified GitHub usernames", "alice")
        self.assertEqual(again["status"], "proposed")

    def test_open_goal_rate_limit_per_proposer(self):
        board = Board(Path(self.dir.name) / "b2.json",
                      Path(self.dir.name) / "l2.jsonl")
        for i in range(MAX_OPEN_GOALS_PER_PROPOSER):
            board.propose(f"Goal number {i} for the swarm", "spammer")
        with self.assertRaises(ValueError):
            board.propose("One goal too many for the swarm", "Spammer")
        # A different proposer is unaffected.
        board.propose("One goal too many for the swarm", "alice")

    def test_note_length_limit(self):
        with self.assertRaises(ValueError):
            self.board.note(self.gid, "Captain650", "n" * 1001)
        noted = self.board.note(self.gid, "Captain650", "n" * 1000)
        self.assertEqual(len(noted["notes"]), 1)

    def test_rules_recorded_in_board_file(self):
        self.board.vote(self.gid, "Captain650", "approve")
        saved = json.loads(self.board_path.read_text())
        self.assertIn("github-verified", saved["rules"]["voter_identity"])
        self.assertIn("self-asserted", saved["rules"]["voter_identity"])
        self.assertIn("duplicate", saved["rules"]["moderation"])


if __name__ == "__main__":
    unittest.main()
