"""Public data exports: JSON + CSV anyone can diff (v0.8).

``python3 -m swarm650 export --out /tmp/swarm650-export`` writes the
swarm's public state — roster summary (squads, roles, reputation
leaders), community board state with tallies, and a transparency
ledger summary — as one JSON document plus flat CSV tables.

Properties, by construction:

- **Deterministic**: sorted keys, sorted rows, fixed CSV columns and
  line endings. Exporting the same state twice yields identical
  bytes, so exports can be diffed and hashed like everything else.
- **Public data only**: the export is built field-by-field from the
  deterministic roster, the public board file, and the public
  ledger. Before anything is written, the whole structure is scanned
  for secrets-shaped field names (``api_key``, ``password``,
  ``token``, …) and the export refuses to write if one appears —
  there is no private data in this system to leak, and this keeps it
  that way if the board or ledger ever grows a new field.
- **Read-only**: exporting never writes to the board or the ledger.

Export to a directory outside the repo (or delete it afterwards):
generated exports are not shipped files, and leaving them in the
tree will — correctly — make ``release --verify`` complain about
files that are not in the manifest.
"""
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from . import __version__
from .agents import ROLES, generate_roster
from .board import tally as board_tally
from .ledger import verify as verify_ledger
from .reputation import earned_scores, load_entries

EXPORT_FORMAT = "captain650-swarm-export/1"

# Field names that must never appear in a public export. Matched as
# substrings of the lowercased key, recursively.
SECRET_FIELD_MARKERS = (
    "secret", "password", "passwd", "api_key", "apikey", "token",
    "credential", "private_key", "authorization", "auth_header",
    "session_key", "access_key",
)


def assert_no_secret_fields(obj, path="$"):
    """Raise ValueError if any dict key looks secrets-shaped."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            lowered = str(key).lower()
            for marker in SECRET_FIELD_MARKERS:
                if marker in lowered:
                    raise ValueError(
                        f"refusing to export secrets-shaped field "
                        f"{path}.{key}")
            assert_no_secret_fields(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for i, value in enumerate(obj):
            assert_no_secret_fields(value, f"{path}[{i}]")


def _roster_summary(roster, entries, top):
    seeded = {a.id: a.reputation for a in roster}
    squads = []
    for squad in sorted({a.squad for a in roster}):
        members = [a for a in roster if a.squad == squad]
        roles = Counter(a.role for a in members)
        squads.append({
            "squad": squad,
            "agents": len(members),
            "roles": {role: roles.get(role, 0) for role in ROLES},
            "seeded_reputation_min": min(a.reputation for a in members),
            "seeded_reputation_max": max(a.reputation for a in members),
        })
    roles = []
    for role in ROLES:
        members = [a for a in roster if a.role == role]
        roles.append({
            "role": role,
            "agents": len(members),
            "seeded_reputation_min": min(
                (a.reputation for a in members), default=None),
            "seeded_reputation_max": max(
                (a.reputation for a in members), default=None),
            "seeded_reputation_mean": round(
                sum(a.reputation for a in members) / len(members), 2)
            if members else None,
        })
    earned = sorted(earned_scores(entries).items(),
                    key=lambda kv: (-kv[1]["score"], kv[0]))
    leaders = [{
        "agent": aid,
        "seeded_score": seeded.get(aid),
        "earned_score": s["score"],
        "accepted": s["accepted"],
        "completed_not_accepted": s["completed_not_accepted"],
        "rejected_over_cap": s["rejected_over_cap"],
    } for aid, s in earned[:top]]
    digest = hashlib.sha256(json.dumps(
        [a.to_dict() for a in roster], sort_keys=True).encode()).hexdigest()
    return {
        "agents": len(roster),
        "squads": len(squads),
        "roles": len(ROLES),
        "roster_sha256": digest,
        "squad_summary": squads,
        "role_summary": roles,
        "reputation_leaders": leaders,
        "agents_with_track_record": len(earned),
        "reputation_note": "leaders are earned scores replayed from "
                           "the ledger; agents without outcomes keep "
                           "their deterministic seeded score",
    }


def _board_summary(board_path):
    path = Path(board_path)
    goals = []
    if path.exists() and path.stat().st_size:
        goals = json.loads(path.read_text(encoding="utf-8")).get(
            "goals", [])
    views = [{**goal, "tally": board_tally(goal)} for goal in goals]
    views.sort(key=lambda g: g["id"])
    return {
        "goals": views,
        "goal_count": len(views),
        "by_status": dict(sorted(Counter(
            g["status"] for g in views).items())),
    }


def _ledger_summary(ledger_path, entries):
    path = Path(ledger_path)
    valid, count = verify_ledger(path) if path.exists() else (False, 0)
    events = Counter(e.get("event", "") for e in entries)
    return {
        "path": str(ledger_path),
        "valid": valid,
        "entries": count,
        "head": entries[-1]["hash"] if entries else None,
        "event_counts": dict(sorted(events.items())),
        "releases": [
            {"seq": e["seq"], "version": e["data"].get("version"),
             "manifest_sha256": e["data"].get("manifest_sha256")}
            for e in entries if e.get("event") == "release"],
    }


def build_export(agents=10000, ledger_path="transparency/ledger.jsonl",
                 board_path="board/tasks.json", top=10) -> dict:
    """The full public export as one deterministic dict."""
    if agents <= 0:
        raise ValueError("agents must be positive")
    roster = generate_roster(agents)
    entries = load_entries(ledger_path)
    export = {
        "format": EXPORT_FORMAT,
        "version": __version__,
        "roster": _roster_summary(roster, entries, top),
        "board": _board_summary(board_path),
        "ledger": _ledger_summary(ledger_path, entries),
        "note": "Public data only: deterministic roster, public board, "
                "public ledger summary. Scanned for secrets-shaped "
                "field names before writing.",
    }
    assert_no_secret_fields(export)
    return export


def _csv_text(fieldnames, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames,
                            lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _csv_tables(export):
    roster, board, ledger = (export["roster"], export["board"],
                             export["ledger"])
    return {
        "roster_squads.csv": _csv_text(
            ["squad", "agents", *ROLES,
             "seeded_reputation_min", "seeded_reputation_max"],
            [{"squad": s["squad"], "agents": s["agents"],
              **s["roles"],
              "seeded_reputation_min": s["seeded_reputation_min"],
              "seeded_reputation_max": s["seeded_reputation_max"]}
             for s in roster["squad_summary"]]),
        "roster_roles.csv": _csv_text(
            ["role", "agents", "seeded_reputation_min",
             "seeded_reputation_max", "seeded_reputation_mean"],
            roster["role_summary"]),
        "reputation_leaders.csv": _csv_text(
            ["agent", "seeded_score", "earned_score", "accepted",
             "completed_not_accepted", "rejected_over_cap"],
            roster["reputation_leaders"]),
        "board_goals.csv": _csv_text(
            ["id", "title", "proposer", "status", "approve", "reject",
             "verified_approve", "verified_reject",
             "self_asserted_approve", "self_asserted_reject",
             "quorum_met", "notes"],
            [{"id": g["id"], "title": g["title"],
              "proposer": g["proposer"], "status": g["status"],
              "approve": g["tally"]["approve"],
              "reject": g["tally"]["reject"],
              "verified_approve": g["tally"]["verified"]["approve"],
              "verified_reject": g["tally"]["verified"]["reject"],
              "self_asserted_approve":
                  g["tally"]["self_asserted"]["approve"],
              "self_asserted_reject":
                  g["tally"]["self_asserted"]["reject"],
              "quorum_met": g["tally"]["quorum_met"],
              "notes": len(g.get("notes") or [])}
             for g in board["goals"]]),
        "ledger_events.csv": _csv_text(
            ["event", "count"],
            [{"event": event, "count": count}
             for event, count in ledger["event_counts"].items()]),
    }


def write_export(out_dir, agents=10000,
                 ledger_path="transparency/ledger.jsonl",
                 board_path="board/tasks.json", top=10) -> dict:
    """Write export.json + CSV tables into out_dir (created if needed).

    Returns a summary with the file list and headline counts. The
    secrets-shaped-field scan runs before anything is written.
    """
    export = build_export(agents, ledger_path, board_path, top)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {"export.json": json.dumps(export, indent=2, sort_keys=True,
                                       ensure_ascii=True) + "\n"}
    files.update(_csv_tables(export))
    for name in sorted(files):
        (out / name).write_text(files[name], encoding="utf-8",
                                newline="\n")
    return {
        "out_dir": str(out),
        "files": sorted(files),
        "agents": export["roster"]["agents"],
        "squads": export["roster"]["squads"],
        "board_goals": export["board"]["goal_count"],
        "ledger_entries": export["ledger"]["entries"],
        "ledger_valid": export["ledger"]["valid"],
    }
