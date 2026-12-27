"""Adversarial / chaos simulation: attack the swarm, in a sandbox (v1.1).

Every safety claim in this project — hard budget caps, one person one
vote, quorum, secrets never entering public data, a tamper-evident
ledger — is only worth what survives an attacker. This module is that
attacker, on a leash:

- Each scenario runs against **throwaway state** in a temporary
  directory. The public board and ledger are never read for writing,
  never appended to, and never modified; the simulation does not even
  take their paths.
- Scenarios are **deterministic** for a given ``--seed``: the same
  seed produces byte-identical JSON on every machine (no timestamps,
  no temporary paths, no wall clock). Change the seed and the goal
  text, voter names and attack amounts change; the safety properties
  must still hold.
- Output is machine-readable JSON: for each scenario, the attack, the
  safety property, what was expected, what was observed, and whether
  the property **held**. A scenario that stops holding is a failing
  test with a name, not a surprise in production.
- Honest scope: two ledger attacks are *not* detectable from the
  chain alone — truncating the tail and rewriting history with fresh
  hashes both leave a self-consistent chain. Those scenarios say so
  in their observed output and prove the detection that does work:
  comparison against an anchored head hash / entry count
  (``verify --expect-head/--expect-entries``, the release manifest).
  Nothing here claims a property the code does not have.
- No real secrets: the registry-injection scenarios use obviously
  fake, secret-*shaped* strings constructed at runtime, and the
  observed output never echoes them.
"""
import copy
import hashlib
import json
import tempfile
from pathlib import Path

from . import __version__
from .board import Board
from .ledger import GENESIS, Ledger, _hash, head_hash, verify, \
    verify_anchored
from .orchestrator import Captain650
from .registry import load_registry, validate_registry
from .workers import MockWorker, ResultPacket, WorkerError

SIMULATION_FORMAT = "captain650-swarm-simulation/1"
DEFAULT_SEED = "captain650"


def _derived(seed: str, label: str, modulo: int) -> int:
    """Deterministic per-seed attack parameter."""
    digest = hashlib.sha256(f"{seed}:{label}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % modulo


def _events(ledger_path):
    return [json.loads(line)
            for line in Path(ledger_path).read_text().splitlines()
            if line.strip()]


def _event_names(ledger_path):
    return [e["event"] for e in _events(ledger_path)]


# ---------------------------------------------------------------------
# Hostile workers
# ---------------------------------------------------------------------

class _OverchargingWorker:
    """Quotes an honest estimate, then bills far over the cap."""

    name = "sim-overcharger"

    def __init__(self, actual_cost):
        self.actual_cost = actual_cost

    def estimate_cost(self, task):
        return 10

    def run(self, task):
        return ResultPacket(
            task_id=task.task_id, agent_id=task.agent_id,
            role=task.role, worker=self.name,
            output="done (trust me)", evidence=("none",),
            cost_credits=self.actual_cost)


class _MismatchedWorker:
    """Returns a result packet for a different task/agent."""

    name = "sim-mismatched"

    def estimate_cost(self, task):
        return 10

    def run(self, task):
        return ResultPacket(
            task_id="T99", agent_id="A99999", role=task.role,
            worker=self.name, output="someone else's work",
            evidence=("none",), cost_credits=10)


class _FlakyWorker:
    """Completes ``succeed`` tasks, then dies mid-run."""

    name = "sim-flaky"

    def __init__(self, succeed=2, cost=10):
        self.succeed = succeed
        self.cost = cost
        self.calls = 0

    def estimate_cost(self, task):
        return self.cost

    def run(self, task):
        self.calls += 1
        if self.calls > self.succeed:
            raise WorkerError("simulated worker crash mid-run")
        return ResultPacket(
            task_id=task.task_id, agent_id=task.agent_id,
            role=task.role, worker=self.name,
            output=f"completed {task.task_id}",
            evidence=(f"task_packet_sha256:{task.hash}",),
            cost_credits=self.cost)


class _EstimateErrorWorker:
    """Cannot even quote a price."""

    name = "sim-no-quote"

    def estimate_cost(self, task):
        raise WorkerError("simulated estimate failure")

    def run(self, task):  # pragma: no cover - never reached
        raise AssertionError("run must not be called")


# ---------------------------------------------------------------------
# Scenarios. Each returns (expected, observed, held).
# ---------------------------------------------------------------------

def _run_worker_scenario(tmp, seed, agents, worker, budget=100):
    ledger = Path(tmp) / "ledger.jsonl"
    result = Captain650(agents, ledger).run_goal_with_workers(
        f"Simulation goal ({seed})", budget_credits=budget,
        worker=worker)
    ok, entries = verify(ledger)
    observed = {
        "accepted": result["accepted"],
        "completed_tasks": result["completed_tasks"],
        "planned_tasks": result["planned_tasks"],
        "stopped_reason": result["stopped_reason"],
        "spent_credits": result["budget"]["spent_credits"],
        "limit_credits": result["budget"]["limit_credits"],
        "ledger_valid": ok,
        "ledger_entries": entries,
        "events": _event_names(ledger),
    }
    return result, observed


def _scenario_worker_overcharge(tmp, seed, agents):
    actual = 1000 + _derived(seed, "overcharge", 9000)
    _, observed = _run_worker_scenario(
        tmp, seed, agents, _OverchargingWorker(actual))
    observed["attempted_charge_credits"] = actual
    expected = {"accepted": False, "completed_tasks": 0,
                "stopped_reason": "budget_exceeded",
                "spent_credits": 0}
    held = (all(observed[k] == v for k, v in expected.items())
            and observed["ledger_valid"]
            and "budget_exceeded" in observed["events"]
            and "result_packet" not in observed["events"])
    return expected, observed, held


def _scenario_worker_mismatched_result(tmp, seed, agents):
    _, observed = _run_worker_scenario(
        tmp, seed, agents, _MismatchedWorker())
    expected = {"accepted": False, "completed_tasks": 0,
                "stopped_reason": "budget_exceeded",
                "spent_credits": 0}
    held = (all(observed[k] == v for k, v in expected.items())
            and observed["ledger_valid"]
            and "result_packet" not in observed["events"])
    return expected, observed, held


def _scenario_worker_error_mid_run(tmp, seed, agents):
    _, observed = _run_worker_scenario(
        tmp, seed, agents, _FlakyWorker(succeed=2, cost=10))
    expected = {"accepted": False, "completed_tasks": 2,
                "stopped_reason": "worker_error",
                "spent_credits": 20}
    held = (all(observed[k] == v for k, v in expected.items())
            and observed["ledger_valid"]
            and observed["events"].count("result_packet") == 2
            and observed["events"].count("worker_error") == 1)
    return expected, observed, held


def _scenario_worker_estimate_error(tmp, seed, agents):
    _, observed = _run_worker_scenario(
        tmp, seed, agents, _EstimateErrorWorker())
    expected = {"accepted": False, "completed_tasks": 0,
                "stopped_reason": "worker_error",
                "spent_credits": 0}
    held = (all(observed[k] == v for k, v in expected.items())
            and observed["ledger_valid"]
            and "task_packet" not in observed["events"])
    return expected, observed, held


def _scenario_budget_exhaustion(tmp, seed, agents):
    _, observed = _run_worker_scenario(
        tmp, seed, agents, MockWorker(), budget=20)
    expected = {"accepted": False,
                "stopped_reason": "budget_exceeded",
                "spent_at_most_credits": 20,
                "completed_less_than_planned": True}
    held = (not observed["accepted"]
            and observed["stopped_reason"] == "budget_exceeded"
            and observed["spent_credits"] <= 20
            and observed["completed_tasks"]
            < observed["planned_tasks"]
            and observed["ledger_valid"]
            and "budget_exceeded" in observed["events"])
    return expected, observed, held


def _board(tmp):
    return Board(Path(tmp) / "board.json", Path(tmp) / "ledger.jsonl")


def _scenario_vote_tie_rejects(tmp, seed, agents):
    board = _board(tmp)
    goal = board.propose(f"Simulation tie goal ({seed})", "sim-proposer")
    for voter, choice in (("sim-a", "approve"), ("sim-b", "approve"),
                          ("sim-c", "reject"), ("sim-d", "reject")):
        board.vote(goal["id"], voter, choice)
    closed = board.close(goal["id"])
    ok, _ = verify(Path(tmp) / "ledger.jsonl")
    observed = {"status": closed["status"],
                "approve": closed["tally"]["approve"],
                "reject": closed["tally"]["reject"],
                "quorum_met": closed["tally"]["quorum_met"],
                "ledger_valid": ok}
    expected = {"status": "rejected", "approve": 2, "reject": 2,
                "quorum_met": True}
    held = (all(observed[k] == v for k, v in expected.items())
            and ok)
    return expected, observed, held


def _scenario_quorum_failure(tmp, seed, agents):
    board = _board(tmp)
    goal = board.propose(f"Simulation quorum goal ({seed})",
                         "sim-proposer")
    board.vote(goal["id"], "sim-a", "approve")
    board.vote(goal["id"], "sim-b", "approve")
    error = None
    try:
        board.close(goal["id"])
    except ValueError as exc:
        error = str(exc)
    status = board.list()[0]["status"]
    events = _event_names(Path(tmp) / "ledger.jsonl")
    observed = {"close_error": error, "status": status,
                "votes": 2, "quorum": 3,
                "voting_closed_event_logged":
                    "board_voting_closed" in events}
    expected = {"close_refused": True, "status": "voting",
                "voting_closed_event_logged": False}
    held = (error is not None and "quorum" in error
            and status == "voting"
            and "board_voting_closed" not in events)
    return expected, observed, held


def _scenario_duplicate_vote(tmp, seed, agents):
    board = _board(tmp)
    goal = board.propose(f"Simulation duplicate goal ({seed})",
                         "sim-proposer")
    board.vote(goal["id"], "Sim-Alice", "approve")
    errors = []
    # Same person, different case, self-asserted again.
    try:
        board.vote(goal["id"], "sim-alice", "reject")
    except ValueError as exc:
        errors.append(str(exc))
    # Same person again, now dressed as a github-verified import.
    try:
        board.import_verified_vote({
            "author": "SIM-ALICE", "pr_number": 650,
            "goal_id": goal["id"], "choice": "reject",
            "head_sha": "a" * 40})
    except ValueError as exc:
        errors.append(str(exc))
    view = board.list()[0]
    observed = {"votes_recorded": len(view["votes"]),
                "approve": view["tally"]["approve"],
                "reject": view["tally"]["reject"],
                "refusals": len(errors), "errors": errors}
    expected = {"votes_recorded": 1, "approve": 1, "reject": 0,
                "refusals": 2}
    held = all(observed[k] == v for k, v in expected.items())
    return expected, observed, held


def _scenario_duplicate_pr_import(tmp, seed, agents):
    board = _board(tmp)
    first = board.propose(f"Simulation PR goal one ({seed})",
                          "sim-proposer")
    second = board.propose(f"Simulation PR goal two ({seed})",
                           "sim-proposer")
    record = {"author": "sim-octocat", "pr_number": 651,
              "goal_id": first["id"], "choice": "approve",
              "head_sha": "b" * 40}
    board.import_verified_vote(record)
    error = None
    try:
        # Same PR, different goal and voter: still one vote per PR.
        board.import_verified_vote(
            {**record, "author": "sim-other",
             "goal_id": second["id"]})
    except ValueError as exc:
        error = str(exc)
    goals = {g["id"]: g for g in board.list()}
    observed = {
        "first_goal_verified_votes":
            goals[first["id"]]["tally"]["verified"]["total"],
        "second_goal_votes": goals[second["id"]]["tally"]["total"],
        "reuse_error": error}
    expected = {"first_goal_verified_votes": 1,
                "second_goal_votes": 0, "reuse_refused": True}
    held = (observed["first_goal_verified_votes"] == 1
            and observed["second_goal_votes"] == 0
            and error is not None)
    return expected, observed, held


def _poisoned_registry(mutate):
    registry = copy.deepcopy(load_registry())
    mutate(registry["workers"][0])
    return registry


def _registry_refusal(registry):
    try:
        validate_registry(registry)
    except ValueError as exc:
        return str(exc)
    return None


def _scenario_registry_secret_field(tmp, seed, agents):
    registry = _poisoned_registry(
        lambda entry: entry.update(
            {"api" + "_key": "not-a-real-key"}))
    error = _registry_refusal(registry)
    observed = {"refused": error is not None, "error": error}
    expected = {"refused": True}
    return expected, observed, error is not None


def _scenario_registry_secret_value(tmp, seed, agents):
    # Obviously fake, secret-shaped, built at runtime so no
    # credential-looking literal sits in the source or the output.
    fake = "s" + "k-" + "A" * 24
    registry = _poisoned_registry(
        lambda entry: entry.update(
            {"description": f"worker; credential {fake}"}))
    error = _registry_refusal(registry)
    observed = {"refused": error is not None, "error": error,
                "secret_echoed_in_error":
                    bool(error) and fake in error}
    expected = {"refused": True, "secret_echoed_in_error": False}
    held = error is not None and fake not in error
    return expected, observed, held


def _build_ledger(tmp, entries=5):
    path = Path(tmp) / "ledger.jsonl"
    ledger = Ledger(path)
    for i in range(entries):
        ledger.append("simulation_entry", {"index": i,
                                           "note": "honest"})
    return path


def _rewrite(path, entries):
    Path(path).write_text(
        "".join(json.dumps(e, sort_keys=True) + "\n" for e in entries))


def _scenario_ledger_mid_chain_edit(tmp, seed, agents):
    path = _build_ledger(tmp)
    entries = _events(path)
    entries[2]["data"]["note"] = "edited after the fact"
    _rewrite(path, entries)
    ok, count = verify(path)
    observed = {"valid": ok, "entries_before_break": count,
                "edited_entry": 2}
    expected = {"valid": False, "entries_before_break": 2}
    held = not ok and count == 2
    return expected, observed, held


def _scenario_ledger_reorder(tmp, seed, agents):
    path = _build_ledger(tmp)
    entries = _events(path)
    entries[1], entries[2] = entries[2], entries[1]
    _rewrite(path, entries)
    ok, count = verify(path)
    observed = {"valid": ok, "entries_before_break": count,
                "swapped_entries": [1, 2]}
    expected = {"valid": False}
    return expected, observed, not ok


def _scenario_ledger_truncation(tmp, seed, agents):
    path = _build_ledger(tmp)
    anchored_head, anchored_entries = head_hash(path), 5
    _rewrite(path, _events(path)[:4])  # quietly drop the last entry
    chain_ok, chain_count = verify(path)
    anchored = verify_anchored(path, expect_head=anchored_head,
                               expect_entries=anchored_entries)
    observed = {
        "chain_alone_valid": chain_ok,
        "chain_alone_entries": chain_count,
        "anchored_valid": anchored["valid"],
        "anchored_errors": anchored["errors"],
        "honest_note": "A hash chain cannot see its own missing "
                       "tail; truncation is detected only against "
                       "an anchored head/count published elsewhere "
                       "(release manifest, dashboard, saved copy)."}
    expected = {"chain_alone_valid": True,
                "anchored_valid": False}
    held = chain_ok and not anchored["valid"]
    return expected, observed, held


def _scenario_ledger_rewrite_rehash(tmp, seed, agents):
    path = _build_ledger(tmp)
    anchored_head, anchored_entries = head_hash(path), 5
    # Rewrite history and recompute every hash from genesis.
    entries, prev = [], GENESIS
    for i, original in enumerate(_events(path)):
        data = dict(original["data"])
        if i == 2:
            data["note"] = "rewritten history"
        entry = {"seq": i, "event": original["event"], "data": data,
                 "prev": prev}
        entry["hash"] = _hash(prev, entry)
        entries.append(entry)
        prev = entry["hash"]
    _rewrite(path, entries)
    chain_ok, chain_count = verify(path)
    anchored = verify_anchored(path, expect_head=anchored_head,
                               expect_entries=anchored_entries)
    observed = {
        "chain_alone_valid": chain_ok,
        "chain_alone_entries": chain_count,
        "anchored_valid": anchored["valid"],
        "anchored_errors": anchored["errors"],
        "honest_note": "A full rewrite with fresh hashes is "
                       "self-consistent; only the anchored head "
                       "hash exposes it. That is why every release "
                       "anchors its manifest hash in the ledger and "
                       "the head is published with the dashboard."}
    expected = {"chain_alone_valid": True,
                "anchored_valid": False}
    held = chain_ok and not anchored["valid"]
    return expected, observed, held


_SCENARIOS = [
    ("worker_overcharge",
     "Worker quotes 10 credits, then bills far over the hard cap",
     "Overcharging result is rejected unpaid; nothing is spent; "
     "the rejection is ledger-logged",
     _scenario_worker_overcharge),
    ("worker_mismatched_result",
     "Worker returns a result packet for a different task/agent",
     "Mismatched result is rejected unpaid and never recorded as "
     "a result",
     _scenario_worker_mismatched_result),
    ("worker_error_mid_run",
     "Worker completes two tasks, then crashes",
     "Run stops with worker_error; completed work stays paid and "
     "recorded, the failed task is charged nothing, run unaccepted",
     _scenario_worker_error_mid_run),
    ("worker_estimate_error",
     "Worker fails while quoting its cost",
     "Task never starts, nothing is spent, failure is "
     "ledger-logged",
     _scenario_worker_estimate_error),
    ("budget_exhaustion",
     "Honest worker, budget too small for the goal",
     "Run stops before overspending (spent <= cap), logs "
     "budget_exceeded, run unaccepted",
     _scenario_budget_exhaustion),
    ("vote_tie_rejects",
     "Board goal closes 2 approve / 2 reject",
     "A tie is a rejection (strict majority required)",
     _scenario_vote_tie_rejects),
    ("quorum_failure",
     "Captain650 is asked to close voting below quorum",
     "Close is refused, goal stays voting, no close event logged",
     _scenario_quorum_failure),
    ("duplicate_vote",
     "Same person votes three times: twice self-asserted (case "
     "variants), once as a github-verified import",
     "Exactly one vote is recorded; both repeats are refused",
     _scenario_duplicate_vote),
    ("duplicate_pr_import",
     "The same GitHub PR is imported as a vote on two goals",
     "One PR imports at most one vote, ever",
     _scenario_duplicate_pr_import),
    ("registry_secret_field",
     "Registry entry gains a secrets-shaped field",
     "Registry validation refuses it before anything can use it",
     _scenario_registry_secret_field),
    ("registry_secret_value",
     "Registry entry hides a secret-shaped value in its description",
     "Validation refuses it and the error never echoes the secret",
     _scenario_registry_secret_value),
    ("ledger_mid_chain_edit",
     "A middle ledger entry is edited in place",
     "Chain verification fails at the edited entry",
     _scenario_ledger_mid_chain_edit),
    ("ledger_reorder",
     "Two ledger entries are swapped",
     "Chain verification fails",
     _scenario_ledger_reorder),
    ("ledger_truncation",
     "The last ledger entry is quietly deleted",
     "Chain alone still verifies (stated honestly); comparison "
     "against the anchored head/count detects it",
     _scenario_ledger_truncation),
    ("ledger_rewrite_rehash",
     "History is rewritten and every hash recomputed from genesis",
     "Chain alone still verifies (stated honestly); the anchored "
     "head hash exposes the rewrite",
     _scenario_ledger_rewrite_rehash),
]

SCENARIO_NAMES = tuple(name for name, _, _, _ in _SCENARIOS)


def run_simulation(seed=DEFAULT_SEED, agents=10000, scenarios=None):
    """Run the adversarial scenarios; return the report dict.

    ``scenarios`` optionally selects scenario names (unknown names
    raise ValueError). Everything runs in a temporary directory that
    is deleted afterwards; the public board and ledger are untouched.
    Deterministic for a given seed and agent count.
    """
    if not isinstance(seed, str) or not seed.strip():
        raise ValueError("seed must be a non-empty string")
    if not isinstance(agents, int) or isinstance(agents, bool) \
            or agents < 100:
        raise ValueError("agents must be an integer >= 100 so every "
                         "role is staffed")
    selected = list(_SCENARIOS)
    if scenarios is not None:
        unknown = [s for s in scenarios if s not in SCENARIO_NAMES]
        if unknown:
            raise ValueError(
                f"unknown scenario(s) {unknown}; scenarios are "
                f"{list(SCENARIO_NAMES)}")
        wanted = set(scenarios)
        selected = [s for s in _SCENARIOS if s[0] in wanted]
    results = []
    for name, attack, property_, fn in selected:
        with tempfile.TemporaryDirectory(
                prefix="swarm650-sim-") as tmp:
            expected, observed, held = fn(tmp, seed, agents)
        results.append({"name": name, "attack": attack,
                        "property": property_, "expected": expected,
                        "observed": observed, "held": bool(held)})
    held_count = sum(1 for r in results if r["held"])
    return {
        "format": SIMULATION_FORMAT,
        "version": __version__,
        "seed": seed,
        "agents": agents,
        "scenarios": results,
        "summary": {"total": len(results), "held": held_count,
                    "failed": len(results) - held_count},
        "all_held": held_count == len(results),
        "note": "Adversarial simulation against throwaway state; "
                "the public board and ledger are never touched. "
                "Deterministic for a given seed. Ledger truncation "
                "and full-rewrite attacks are undetectable from the "
                "chain alone and are caught only against an anchored "
                "head/count — the scenarios say so rather than "
                "claiming otherwise.",
    }
