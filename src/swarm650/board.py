"""Community task board: public goals, public votes (v0.5; verified
GitHub votes and moderation limits v0.7).

Honest scope — read this before trusting a vote count:

There is no server. The board is a JSON file in the repository
(``board/tasks.json``), changed through the CLI below and reviewed like
any other change (e.g. in a pull request). Every proposal, vote, status
transition and dispatch result is also appended to the public
hash-chained transparency ledger, so the board's history cannot be
quietly rewritten: editing ``tasks.json`` without a matching ledger
event is visible to anyone who compares the two.

Two kinds of vote, always reported separately in the tally:

- SELF-ASSERTED votes (``board vote``): the voter ID is a string the
  voter typed. One vote per voter ID per goal is enforced, but the
  code cannot prove two IDs are two people.
- GITHUB-VERIFIED votes (``board import-vote``, v0.7): a maintainer
  imports a JSON record of the GitHub pull request that cast the vote
  (author login, PR number, goal ID, choice, head SHA). The vote is
  bound to that GitHub username and the PR record is stored on the
  board entry and in the ledger event, so anyone can open the PR and
  check it. Honest limit: this tool trusts the record it is handed —
  it makes no network call and cannot itself prove the PR exists.
  The maintainer procedure (fetch the record from GitHub, never from
  the voter) is in GOVERNANCE.md; that procedure is what makes the
  vote verified, and the stored PR number + head SHA make a forged
  import detectable after the fact.

One person, one vote, across both kinds: a self-asserted vote from
``alice`` blocks a verified vote from GitHub user ``Alice`` on the
same goal, and vice versa (IDs compare case-insensitively). One PR
imports at most one vote, ever.

Rules (enforced in code, recorded in the board file):
- Lifecycle: proposed -> voting -> accepted/rejected -> in_progress
  -> done. The first vote opens voting; only Captain650 closes voting
  and dispatches accepted goals to the worker run.
- Quorum: at least QUORUM votes before voting can close.
- Threshold: accepted iff approvals strictly exceed rejections
  (a tie is a rejection). Captain650 is boss: dispatch, budget and
  the final acceptance vote of a worker run stay with the swarm's
  reviewer/auditor vote, not the board tally.
- Moderation (v0.7): title/description/note length limits, duplicate
  open goals rejected (normalized title, any proposer), and at most
  MAX_OPEN_GOALS_PER_PROPOSER open goals per proposer. Rejections are
  loud errors, never silent edits; the limits are recorded in the
  board file's rules.
"""
import hashlib
import json
import re
from pathlib import Path

from .ledger import Ledger

BOARD_FORMAT = "captain650-swarm-board/1"
DEFAULT_BOARD = "board/tasks.json"
REPO = "Kunal650/captain650-swarm"
QUORUM = 3
STATUSES = ("proposed", "voting", "accepted", "rejected",
            "in_progress", "done")
CHOICES = ("approve", "reject")
IDENTITIES = ("self-asserted", "github-verified")
# Moderation limits (v0.7). Generous for real goals, hard stops for spam.
TITLE_MIN, TITLE_MAX = 3, 120
DESCRIPTION_MAX = 2000
NOTE_MAX = 1000
NAME_MAX = 64
MAX_OPEN_GOALS_PER_PROPOSER = 5
OPEN_STATUSES = ("proposed", "voting", "accepted", "in_progress")
# GitHub usernames: alphanumeric or single hyphens, max 39 chars,
# never starting or ending with a hyphen.
_GITHUB_LOGIN = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")
_HEAD_SHA = re.compile(r"^[0-9a-f]{40}$")


def _identity_key(voter: str) -> str:
    """One person, one vote: IDs compare case-insensitively."""
    return voter.strip().casefold()


def _vote_identity(vote: dict) -> str:
    # Votes cast before v0.7 have no identity field: self-asserted.
    return vote.get("identity", "self-asserted")


def _normalized_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.casefold()).strip()


def goal_id(title: str, proposer: str) -> str:
    """Deterministic ID: same proposer + same title, same goal."""
    key = f"{proposer.strip()}\n{title.strip().lower()}"
    return "G-" + hashlib.sha256(key.encode()).hexdigest()[:10]


def tally(entry: dict) -> dict:
    """Vote counts, with verified and self-asserted reported separately."""
    def counts(identity):
        votes = [v for v in entry["votes"]
                 if identity is None or _vote_identity(v) == identity]
        approve = sum(1 for v in votes if v["choice"] == "approve")
        reject = sum(1 for v in votes if v["choice"] == "reject")
        return {"approve": approve, "reject": reject,
                "total": approve + reject}

    total = counts(None)
    return {**total, "quorum": QUORUM,
            "quorum_met": total["total"] >= QUORUM,
            "verified": counts("github-verified"),
            "self_asserted": counts("self-asserted")}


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
                "voter_identity": "two kinds, tallied separately: "
                                  "self-asserted strings (board vote) "
                                  "and github-verified votes bound to "
                                  "the GitHub username on the PR that "
                                  "cast the vote (board import-vote; "
                                  "the record is fetched from GitHub "
                                  "by a maintainer, see GOVERNANCE.md). "
                                  "One vote per person per goal across "
                                  "both kinds, enforced in code",
                "moderation": f"title {TITLE_MIN}-{TITLE_MAX} chars, "
                              f"description <= {DESCRIPTION_MAX} chars, "
                              f"note <= {NOTE_MAX} chars; duplicate "
                              "open goals rejected; at most "
                              f"{MAX_OPEN_GOALS_PER_PROPOSER} open "
                              "goals per proposer",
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
        description = description.strip()
        if not title or not proposer:
            raise ValueError("title and proposer are required")
        if not TITLE_MIN <= len(title) <= TITLE_MAX:
            raise ValueError(f"title must be {TITLE_MIN}-{TITLE_MAX} "
                             f"characters (got {len(title)})")
        if len(description) > DESCRIPTION_MAX:
            raise ValueError(f"description must be at most "
                             f"{DESCRIPTION_MAX} characters "
                             f"(got {len(description)})")
        if len(proposer) > NAME_MAX:
            raise ValueError(f"proposer must be at most {NAME_MAX} "
                             "characters")
        gid = goal_id(title, proposer)
        if any(e["id"] == gid for e in self.goals):
            raise ValueError(f"goal already on the board: {gid}")
        normalized = _normalized_title(title)
        for e in self.goals:
            if (e["status"] in OPEN_STATUSES
                    and _normalized_title(e["title"]) == normalized):
                raise ValueError(
                    f"duplicate of open goal {e['id']} "
                    f"({e['title']!r}, status {e['status']}); "
                    "vote on that goal instead of re-proposing it")
        open_mine = sum(1 for e in self.goals
                        if e["status"] in OPEN_STATUSES
                        and _identity_key(e["proposer"])
                        == _identity_key(proposer))
        if open_mine >= MAX_OPEN_GOALS_PER_PROPOSER:
            raise ValueError(
                f"{proposer} already has {open_mine} open goals "
                f"(limit {MAX_OPEN_GOALS_PER_PROPOSER}); wait for one "
                "to close before proposing another")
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

    def _cast_vote(self, entry: dict, vote: dict) -> dict:
        """Shared path for both vote kinds: checks, ledger, save."""
        gid, voter = entry["id"], vote["voter"]
        if entry["status"] not in ("proposed", "voting"):
            raise ValueError(f"voting is not open for {gid} "
                             f"(status: {entry['status']})")
        if any(_identity_key(v["voter"]) == _identity_key(voter)
               for v in entry["votes"]):
            raise ValueError(
                f"{voter} has already voted on {gid}; one vote per "
                "person, across self-asserted and github-verified "
                "votes alike")
        entry["votes"].append(vote)
        data = {"goal_id": gid, "voter": voter,
                "choice": vote["choice"], "tally": tally(entry),
                "voter_identity": vote["identity"]}
        if "github" in vote:
            data["github"] = vote["github"]
        self.ledger.append("board_vote_cast", data)
        if entry["status"] == "proposed":
            self._transition(entry, "voting", by=voter,
                             reason="first vote cast")
        self.save()
        return self.view(entry)

    def vote(self, gid: str, voter: str, choice: str) -> dict:
        """Cast a self-asserted vote: the ID is a string you typed."""
        voter = voter.strip()
        if not voter:
            raise ValueError("voter ID is required")
        if len(voter) > NAME_MAX:
            raise ValueError(f"voter ID must be at most {NAME_MAX} "
                             "characters")
        if choice not in CHOICES:
            raise ValueError(f"choice must be one of {CHOICES}")
        return self._cast_vote(self._find(gid), {
            "voter": voter, "choice": choice,
            "identity": "self-asserted"})

    def import_verified_vote(self, record: dict) -> dict:
        """Import a GitHub-verified vote from a PR record (v0.7).

        ``record`` is a JSON object a maintainer fetched from GitHub
        (never supplied by the voter — see GOVERNANCE.md):

            {"author": "octocat", "pr_number": 12,
             "goal_id": "G-0123456789", "choice": "approve",
             "head_sha": "<40 hex chars>",
             "repo": "Kunal650/captain650-swarm"}   # repo optional

        The vote is bound to the PR author's GitHub username; the PR
        number and head SHA are stored on the board and in the ledger
        so anyone can re-check the PR. This method makes no network
        call and trusts the record — the maintainer fetch procedure
        is the verification. Mismatches (wrong repo, a claimed voter
        who is not the PR author, malformed login/SHA/PR number) are
        rejected, as is re-importing the same PR.
        """
        if not isinstance(record, dict):
            raise ValueError("PR record must be a JSON object")
        author = str(record.get("author", "")).strip()
        goal = str(record.get("goal_id", "")).strip()
        choice = record.get("choice")
        head_sha = str(record.get("head_sha", "")).strip().lower()
        pr_number = record.get("pr_number")
        repo = record.get("repo", REPO)
        if repo != REPO:
            raise ValueError(f"PR record is for repo {repo!r}, "
                             f"not {REPO!r}")
        if not _GITHUB_LOGIN.match(author):
            raise ValueError(f"not a valid GitHub username: {author!r}")
        claimed = record.get("voter")
        if claimed is not None and _identity_key(str(claimed)) \
                != _identity_key(author):
            raise ValueError(
                f"claimed voter {claimed!r} is not the PR author "
                f"{author!r}; a verified vote belongs to the author")
        if not isinstance(pr_number, int) or isinstance(pr_number, bool) \
                or pr_number <= 0:
            raise ValueError(f"pr_number must be a positive integer, "
                             f"got {pr_number!r}")
        if not _HEAD_SHA.match(head_sha):
            raise ValueError("head_sha must be a 40-character hex "
                             f"commit SHA, got {head_sha!r}")
        if choice not in CHOICES:
            raise ValueError(f"choice must be one of {CHOICES}")
        entry = self._find(goal)
        for e in self.goals:
            for v in e["votes"]:
                if v.get("github", {}).get("pr_number") == pr_number:
                    raise ValueError(
                        f"PR #{pr_number} already imported as a vote "
                        f"on {e['id']}; one PR imports at most one vote")
        return self._cast_vote(entry, {
            "voter": author, "choice": choice,
            "identity": "github-verified",
            "github": {"login": author, "pr_number": pr_number,
                       "head_sha": head_sha, "repo": REPO}})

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

    def dispatch(self, gid: str, budget_credits: int = None,
                 agents: int = 10000, worker=None, template_id=None,
                 templates_path="templates/tasks.json",
                 worker_selection=None) -> dict:
        """Captain650 runs an accepted goal through the worker pipeline.

        The run is budget-capped exactly like ``swarm650 work``; its
        summary is linked back onto the board entry and the ledger.
        A run the swarm does not accept leaves the goal in_progress
        (with the result recorded) so it can be dispatched again.

        With ``template_id`` (v1.0) the goal runs as that task
        template instead of the default task plan: the
        ``template_instantiated`` event is recorded before the run,
        and the budget defaults to the template's suggested credits
        (100 without a template). ``worker_selection`` metadata (from
        the worker registry) is recorded in the dispatch and
        worker-run events. Neither option weakens the budget cap or
        the reviewer/auditor vote, and an unknown template is
        rejected before the board or ledger changes.
        """
        from .orchestrator import Captain650  # avoid a cycle at import
        entry = self._find(gid)
        retry = (entry["status"] == "in_progress"
                 and entry["result"] is not None
                 and not entry["result"]["accepted"])
        if entry["status"] != "accepted" and not retry:
            raise ValueError(f"only accepted goals can be dispatched; "
                             f"{gid} is {entry['status']}")
        library = template = None
        if template_id is not None:
            from .templates import get_template, load_templates
            library = load_templates(templates_path)
            template = get_template(library, template_id)
            if budget_credits is None:
                budget_credits = template["budget_guidance"][
                    "suggested_credits"]
        if budget_credits is None:
            budget_credits = 100
        if entry["status"] == "accepted":
            self._transition(entry, "in_progress", by="Captain650",
                             reason="dispatched to worker run")
        dispatched = {
            "goal_id": gid, "title": entry["title"],
            "budget_credits": budget_credits, "boss": "Captain650",
        }
        if template is not None:
            from .templates import template_hash
            dispatched["template"] = {
                "id": template["id"], "version": template["version"],
                "sha256": template_hash(template)}
        if worker_selection is not None:
            dispatched["worker_selection"] = worker_selection
        self.ledger.append("board_dispatched", dispatched)
        self.save()
        # Same ledger file: the worker run's packets/decisions land in
        # the same public chain, right after the dispatch event.
        if template is not None:
            from .templates import run_template
            run = run_template(
                library, template_id, entry["title"],
                budget_credits=budget_credits, worker=worker,
                worker_selection=worker_selection, agents=agents,
                ledger_path=self.ledger.path)
        else:
            captain = Captain650(agents, self.ledger.path)
            run = captain.run_goal_with_workers(
                entry["title"], budget_credits=budget_credits,
                worker=worker, worker_selection=worker_selection)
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
        if template is not None:
            entry["result"]["template"] = run["template"]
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
        if len(text) > NOTE_MAX:
            raise ValueError(f"note must be at most {NOTE_MAX} "
                             f"characters (got {len(text)})")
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
