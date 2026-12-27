"""Community task board: public goals, public votes (v0.5).

Honest scope — read this before trusting a vote count:

There is no server. The board is a JSON file in the repository
(``board/tasks.json``), changed through the CLI below and reviewed like
any other change (e.g. in a pull request). Every proposal, vote, status
transition and dispatch result is also appended to the public
hash-chained transparency ledger, so the board's history cannot be
quietly rewritten: editing ``tasks.json`` without a matching ledger
event is visible to anyone who compares the two.

Voter IDs are SELF-ASSERTED strings in this version. The code enforces
one vote per voter ID per goal, but it cannot prove that two IDs are
two different people, or that an ID belongs to who it claims. Treat
tallies as a public signal, not a verified election. The upgrade path
is to bind voter IDs to an identity the repo already trusts — GitHub
usernames on the pull request that casts the vote first, signed votes
later — without changing the board format: ``voter`` stays a string,
it just becomes a verified one.

Rules (enforced in code, recorded in the board file):
- Lifecycle: proposed -> voting -> accepted/rejected -> in_progress
  -> done. The first vote opens voting; only Captain650 closes voting
  and dispatches accepted goals to the worker run.
- Quorum: at least QUORUM votes before voting can close.
- Threshold: accepted iff approvals strictly exceed rejections
  (a tie is a rejection). Captain650 is boss: dispatch, budget and
  the final acceptance vote of a worker run stay with the swarm's
  reviewer/auditor vote, not the board tally.
"""
import hashlib
import json
from pathlib import Path

from .ledger import Ledger

BOARD_FORMAT = "captain650-swarm-board/1"
DEFAULT_BOARD = "board/tasks.json"
QUORUM = 3
STATUSES = ("proposed", "voting", "accepted", "rejected",
            "in_progress", "done")
CHOICES = ("approve", "reject")


def goal_id(title: str, proposer: str) -> str:
    """Deterministic ID: same proposer + same title, same goal."""
    key = f"{proposer.strip()}\n{title.strip().lower()}"
    return "G-" + hashlib.sha256(key.encode()).hexdigest()[:10]


def tally(entry: dict) -> dict:
    approvals = sum(1 for v in entry["votes"] if v["choice"] == "approve")
    rejections = sum(1 for v in entry["votes"] if v["choice"] == "reject")
    return {"approve": approvals, "reject": rejections,
            "total": approvals + rejections, "quorum": QUORUM,
            "quorum_met": approvals + rejections >= QUORUM}


class Board:
    """The public task board, backed by a JSON file plus the ledger."""

    def __init__(self, board_path=DEFAULT_BOARD,
                 ledger_path="transparency/ledger.jsonl"):
        self.board_path = Path(board_path)
        self.ledger = Ledger(ledger_path)
        if self.board_path.exists() and self.board_path.stat().st_size:
            data = json.loads(self.board_path.read_text(encoding="utf-8"))
            if data.get("format") != BOARD_FORMAT:
                raise ValueError(f"unknown board format: "
                                 f"{data.get('format')!r}")
            self.goals = data["goals"]
        else:
            self.goals = []

    # -- persistence -------------------------------------------------
    def save(self):
        self.board_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "format": BOARD_FORMAT,
            "rules": {
                "quorum": QUORUM,
                "threshold": "accepted iff approve > reject at close; "
                             "a tie is a rejection",
                "voter_identity": "self-asserted strings, not verified "
                                  "identity; one vote per voter ID "
                                  "per goal is enforced in code",
                "boss": "Captain650 closes voting and dispatches "
                        "accepted goals",
            },
            "goals": self.goals,
        }
        text = json.dumps(data, indent=2, sort_keys=True,
                          ensure_ascii=True) + "\n"
        self.board_path.write_text(text, encoding="utf-8")

    def _find(self, gid: str) -> dict:
        for entry in self.goals:
            if entry["id"] == gid:
                return entry
        raise ValueError(f"no such goal on the board: {gid}")

    def _transition(self, entry: dict, to: str, by: str, reason: str):
        frm = entry["status"]
        entry["status"] = to
        entry["transitions"].append(
            {"from": frm, "to": to, "by": by, "reason": reason})
        self.ledger.append("board_status_changed", {
            "goal_id": entry["id"], "title": entry["title"],
            "from": frm, "to": to, "by": by, "reason": reason,
        })

    # -- public API --------------------------------------------------
    def propose(self, title: str, proposer: str,
                description: str = "") -> dict:
        title, proposer = title.strip(), proposer.strip()
        if not title or not proposer:
            raise ValueError("title and proposer are required")
        gid = goal_id(title, proposer)
        if any(e["id"] == gid for e in self.goals):
            raise ValueError(f"goal already on the board: {gid}")
        entry = {
            "id": gid, "title": title, "description": description.strip(),
            "proposer": proposer, "status": "proposed", "votes": [],
            "transitions": [{"from": None, "to": "proposed",
                             "by": proposer, "reason": "proposed"}],
            "notes": [],
            "result": None,
        }
        self.goals.append(entry)
        self.ledger.append("board_goal_proposed", {
            "goal_id": gid, "title": title,
            "description": entry["description"], "proposer": proposer,
        })
        self.save()
        return self.view(entry)

    def vote(self, gid: str, voter: str, choice: str) -> dict:
        voter = voter.strip()
        if not voter:
            raise ValueError("voter ID is required")
        if choice not in CHOICES:
            raise ValueError(f"choice must be one of {CHOICES}")
        entry = self._find(gid)
        if entry["status"] not in ("proposed", "voting"):
            raise ValueError(f"voting is not open for {gid} "
                             f"(status: {entry['status']})")
        if any(v["voter"] == voter for v in entry["votes"]):
            raise ValueError(f"{voter} has already voted on {gid}; "
                             "one vote per voter ID")
        entry["votes"].append({"voter": voter, "choice": choice})
        self.ledger.append("board_vote_cast", {
            "goal_id": gid, "voter": voter, "choice": choice,
            "tally": tally(entry),
            "voter_identity": "self-asserted (v0.5)",
        })
        if entry["status"] == "proposed":
            self._transition(entry, "voting", by=voter,
                             reason="first vote cast")
        self.save()
        return self.view(entry)

    def close(self, gid: str, by: str = "Captain650") -> dict:
        """Captain650 closes voting; quorum + strict majority decide."""
        entry = self._find(gid)
        if entry["status"] not in ("proposed", "voting"):
            raise ValueError(f"voting already closed for {gid} "
                             f"(status: {entry['status']})")
        t = tally(entry)
        if not t["quorum_met"]:
            raise ValueError(f"quorum not met for {gid}: {t['total']} "
                             f"vote(s), need {QUORUM}")
        outcome = "accepted" if t["approve"] > t["reject"] else "rejected"
        self.ledger.append("board_voting_closed", {
            "goal_id": gid, "title": entry["title"], "tally": t,
            "outcome": outcome, "closed_by": by,
        })
        self._transition(entry, outcome, by=by,
                         reason=f"voting closed: {t['approve']} approve, "
                                f"{t['reject']} reject")
        self.save()
        return self.view(entry)

    def dispatch(self, gid: str, budget_credits: int = 100,
                 agents: int = 10000, worker=None) -> dict:
        """Captain650 runs an accepted goal through the worker pipeline.

        The run is budget-capped exactly like ``swarm650 work``; its
        summary is linked back onto the board entry and the ledger.
        A run the swarm does not accept leaves the goal in_progress
        (with the result recorded) so it can be dispatched again.
        """
        from .orchestrator import Captain650  # avoid a cycle at import
        entry = self._find(gid)
        retry = (entry["status"] == "in_progress"
                 and entry["result"] is not None
                 and not entry["result"]["accepted"])
        if entry["status"] != "accepted" and not retry:
            raise ValueError(f"only accepted goals can be dispatched; "
                             f"{gid} is {entry['status']}")
        if entry["status"] == "accepted":
            self._transition(entry, "in_progress", by="Captain650",
                             reason="dispatched to worker run")
        self.ledger.append("board_dispatched", {
            "goal_id": gid, "title": entry["title"],
            "budget_credits": budget_credits, "boss": "Captain650",
        })
        self.save()
        # Same ledger file: the worker run's packets/decisions land in
        # the same public chain, right after the dispatch event.
        captain = Captain650(agents, self.ledger.path)
        run = captain.run_goal_with_workers(
            entry["title"], budget_credits=budget_credits, worker=worker)
        # Our Ledger object is stale after the run appended; resync.
        self.ledger = Ledger(self.ledger.path)
        entry["result"] = {
            "accepted": run["accepted"], "worker": run["worker"],
            "completed_tasks": run["completed_tasks"],
            "planned_tasks": run["planned_tasks"],
            "budget": run["budget"],
            "stopped_reason": run["stopped_reason"],
            "reviewer_approvals": run["approvals"],
            "reviewer_voters": run["voters"],
        }
        self.ledger.append("board_result_linked", {
            "goal_id": gid, "title": entry["title"],
            "result": entry["result"],
        })
        if run["accepted"]:
            self._transition(entry, "done", by="Captain650",
                             reason="worker run accepted by "
                                    "reviewer/auditor vote")
        self.save()
        return self.view(entry)

    def note(self, gid: str, by: str, text: str) -> dict:
        """Append a public progress note to a goal (v0.6).

        A note changes no status and casts no vote: it is how shipped
        work is marked honestly on a goal that is still voting (for
        example below quorum), instead of faking votes or closing it.
        The note lands on the board entry and in the ledger together.
        """
        by, text = by.strip(), text.strip()
        if not by or not text:
            raise ValueError("note author and text are required")
        entry = self._find(gid)
        entry.setdefault("notes", []).append({"by": by, "text": text})
        self.ledger.append("board_note_added", {
            "goal_id": gid, "title": entry["title"],
            "by": by, "text": text, "status": entry["status"],
        })
        self.save()
        return self.view(entry)

    def view(self, entry: dict) -> dict:
        return {**entry, "tally": tally(entry)}

    def list(self, status: str = None) -> list:
        if status is not None and status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        return [self.view(e) for e in self.goals
                if status is None or e["status"] == status]
