"""Earned agent reputation, replayed from the public ledger (v0.6).

Every agent starts with a deterministic seeded score (see
``agents.generate_roster``). That seed is only a starting prior for
agents with no track record. Once an agent has worker outcomes in the
public transparency ledger, its reputation is *earned*: computed
solely from those outcomes by the formula below, so anyone with the
ledger can replay history and recompute every score exactly. There is
no hidden reputation database.

What counts as an outcome (all read from ledger events):

- ``accepted``: a ``result_packet`` from a worker run whose following
  ``decision`` event accepted the run (all tasks completed within
  budget and the reviewer/auditor vote passed).
- ``completed_not_accepted``: a ``result_packet`` from a run whose
  decision did not accept it (for example a later task blew the
  budget). The work was done and paid for, but the run failed.
- ``rejected_over_cap``: a ``budget_exceeded`` event carrying a
  ``result_packet_hash`` — the worker returned a result whose actual
  cost exceeded the hard cap, so it was rejected and not charged.
  A ``budget_exceeded`` event *without* a result hash means the task
  was never started because its estimate did not fit the remaining
  budget; that is the orchestrator's budget, not the agent's fault,
  and it does not count against the agent.

Formula for an agent with A accepted, C completed-not-accepted and
B rejected-over-cap outcomes (A + C + B > 0)::

    score = clamp(round(
        50 + 40 * (A - C - B) / (A + C + B)
           + min(10, 2 * A) - min(10, 2 * B)
    ), 0, 100)

So one accepted result scores 92, eight accepted results score 100,
one completed-but-unaccepted result scores 10, and a mixed record
lands near the neutral 50. Agents with no outcomes keep their seeded
score. Captain650 picks agents and counts reviewer/auditor approvals
using these effective (earned where available) scores.
"""
import json
from dataclasses import replace
from pathlib import Path

FORMULA = ("clamp(round(50 + 40*(A-C-B)/(A+C+B) + min(10,2*A) "
           "- min(10,2*B)), 0, 100) for agents with outcomes; "
           "seeded score otherwise")


def load_entries(ledger_path) -> list:
    """Ledger entries from a JSONL file; [] if it does not exist yet."""
    p = Path(ledger_path)
    if not p.exists() or not p.stat().st_size:
        return []
    return [json.loads(line) for line in
            p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _blank() -> dict:
    return {"accepted": 0, "completed_not_accepted": 0,
            "rejected_over_cap": 0}


def outcome_counts(entries) -> dict:
    """Per-agent outcome counts, replayed in ledger order.

    Result packets accumulate as "pending" until the run's ``decision``
    event settles them as accepted or completed-not-accepted. A
    ``worker_run_started`` event resets the pending set (a new run).
    Pending results with no decision yet (a run in flight, or a ledger
    truncated mid-run) count for nothing until decided.
    """
    counts = {}
    pending = []  # agent_ids with result_packets awaiting a decision
    for entry in entries:
        event, data = entry.get("event"), entry.get("data", {})
        if event == "worker_run_started":
            pending = []
        elif event == "result_packet":
            agent_id = data.get("packet", {}).get("agent_id")
            if agent_id:
                pending.append(agent_id)
        elif event == "budget_exceeded" and "result_packet_hash" in data:
            agent_id = data.get("agent")
            if agent_id:
                counts.setdefault(agent_id, _blank())[
                    "rejected_over_cap"] += 1
        elif event == "decision" and pending:
            key = ("accepted" if data.get("accepted")
                   else "completed_not_accepted")
            for agent_id in pending:
                counts.setdefault(agent_id, _blank())[key] += 1
            pending = []
    return counts


def earned_score(counts: dict) -> int:
    """The documented formula; counts must have at least one outcome."""
    a = counts["accepted"]
    c = counts["completed_not_accepted"]
    b = counts["rejected_over_cap"]
    total = a + c + b
    if total == 0:
        raise ValueError("earned_score needs at least one outcome")
    raw = 50 + 40 * (a - c - b) / total + min(10, 2 * a) - min(10, 2 * b)
    return max(0, min(100, round(raw)))


def earned_scores(entries) -> dict:
    """{agent_id: {counts..., score}} for agents with a track record."""
    return {agent_id: {**counts, "score": earned_score(counts)}
            for agent_id, counts in outcome_counts(entries).items()}


def apply_reputation(roster, entries) -> list:
    """Roster with earned scores replacing seeded ones where earned."""
    scores = earned_scores(entries)
    return [replace(agent, reputation=scores[agent.id]["score"])
            if agent.id in scores else agent
            for agent in roster]


def reputation_report(ledger_path="transparency/ledger.jsonl",
                      agents=10000, top=10, agent_id=None) -> dict:
    """Public report: formula, agents with track records, top scores."""
    from .agents import generate_roster  # local: avoid import cycle noise
    roster = generate_roster(agents)
    seeded = {a.id: a.reputation for a in roster}
    scores = earned_scores(load_entries(ledger_path))
    earned = [{"agent": aid, "seeded_score": seeded.get(aid),
               "earned_score": s["score"],
               "accepted": s["accepted"],
               "completed_not_accepted": s["completed_not_accepted"],
               "rejected_over_cap": s["rejected_over_cap"]}
              for aid, s in scores.items()]
    earned.sort(key=lambda r: (-r["earned_score"], r["agent"]))
    report = {
        "formula": FORMULA,
        "agents_registered": len(roster),
        "agents_with_track_record": len(earned),
        "top_earned": earned[:top],
    }
    if agent_id:
        match = next((r for r in earned if r["agent"] == agent_id), None)
        report["agent"] = match or {
            "agent": agent_id, "seeded_score": seeded.get(agent_id),
            "earned_score": None,
            "note": "no worker outcomes in the ledger yet; "
                    "seeded score applies"}
    return report
