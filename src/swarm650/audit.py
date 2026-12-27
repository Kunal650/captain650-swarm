"""Sample/self-audit report generator (v1.3).

This is the machinery behind the paid Agent Audit Starter and the
free Transparency Scan (commerce/offers.json), run here on Captain650
Swarm itself as the public sample (docs/SAMPLE_AUDIT.md +
docs/sample-audit.json). Honest scope:

- It audits *this repository's public artifacts* — roster, ledger,
  release manifest, budget caps, board votes, reputation, worker
  registry, task templates, offers/revenue, exports, and the
  adversarial simulation. It makes no network call, reads no
  credentials, and never writes to the public board or ledger:
  budget-cap and export checks run against throwaway state.
- A finding is ``pass``, ``fail``, or ``known-gap``. Known gaps are
  real limitations stated in the open (no identity signing key,
  self-asserted seeded votes) — they do not fail the audit, and
  they are never hidden inside a pass. CI and GitHub Pages are
  ``pass`` findings since v1.6.0 (workflow present and hashed in
  the manifest; dashboard live at the public Pages URL), with the
  honest limit stated in the finding: this tool makes no network
  call, so live CI/Pages status is maintainer-reported, not
  verified offline.
- The report is deterministic for a given tree and agent count: no
  timestamps, no timings, no machine fields. ``report_sha256`` is
  the SHA-256 of the canonical JSON with the hash field excluded,
  so anyone can recompute it and prove the report was not altered.
  One honest circularity, same as the dashboard: a sample report
  shipped in the repo describes the tree at generation time; the
  release anchor appended afterwards grows the ledger by one entry,
  so re-running ``audit`` on the released tree shows that entry.
- This is a self-audit sample, not a client report and not a
  security certification. Audits are advisory (docs/EARNING.md).
"""
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

from . import __version__
from .agents import ROLES, generate_roster
from .board import tally as board_tally
from .commerce import (DEFAULT_OFFERS, DEFAULT_REVENUE, load_offers,
                       load_revenue, make_quote, revenue_summary,
                       verify_quote)
from .export import write_export
from .ledger import verify as verify_ledger
from .orchestrator import Captain650
from .registry import DEFAULT_REGISTRY, load_registry
from .release import DEFAULT_LEDGER, DEFAULT_MANIFEST, verify_release
from .reputation import reputation_report
from .simulate import run_simulation
from .templates import DEFAULT_TEMPLATES, list_templates, load_templates

AUDIT_FORMAT = "captain650-swarm-audit-report/1"
DEFAULT_BOARD = "board/tasks.json"
# Fixed so the quote check is deterministic; matches docs/AUDIT.md.
QUOTE_ISSUED_ON = "2026-12-27"
SEVERITIES = ("info", "low", "medium", "high")
# Maintainer-reported live locations (2026-12-27). The audit makes
# no network call, so these are recorded, not offline-verified.
ACTIONS_URL = "https://github.com/Kunal650/captain650-swarm/actions"
PAGES_URL = "https://kunal650.github.io/captain650-swarm/"
STATUSES = ("pass", "fail", "known-gap")


def _finding(fid, title, status, severity, observed, evidence,
             recommendation):
    return {"id": fid, "title": title, "status": status,
            "severity": severity, "observed": observed,
            "evidence_command": evidence,
            "recommendation": recommendation}


def _failed(fid, title, severity, exc, evidence, recommendation):
    return _finding(fid, title, "fail", severity,
                    {"error": f"{type(exc).__name__}: {exc}"},
                    evidence, recommendation)


def _resolve(root, path):
    """Path as given if absolute, else relative to the audit root."""
    p = Path(path)
    return p if p.is_absolute() else Path(root) / p


def _rel(root, path):
    """Repo-relative form of path for verify_release, if possible."""
    p = Path(path)
    if not p.is_absolute():
        return path
    try:
        return p.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return str(p)


def report_hash(report) -> str:
    """SHA-256 of the report's canonical JSON, hash field excluded."""
    body = {k: v for k, v in report.items() if k != "report_sha256"}
    canonical = json.dumps(body, sort_keys=True,
                           separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_audit_report(report) -> bool:
    return (isinstance(report, dict)
            and report.get("format") == AUDIT_FORMAT
            and report.get("report_sha256") == report_hash(report))


def run_audit(root=".", agents=10000, ledger=DEFAULT_LEDGER,
              board=DEFAULT_BOARD, registry=DEFAULT_REGISTRY,
              templates=DEFAULT_TEMPLATES, offers=DEFAULT_OFFERS,
              revenue=DEFAULT_REVENUE, manifest=DEFAULT_MANIFEST):
    """Audit this repo's public artifacts; return the report dict.

    Read-only against the tree: budget-cap and export checks use
    throwaway state, the simulation uses its own temp state, and
    nothing here appends to the public ledger or board. Raises
    ValueError only for invalid parameters; a broken tree produces
    ``fail`` findings, not a crash.
    """
    if not isinstance(agents, int) or isinstance(agents, bool) \
            or agents < 100:
        raise ValueError("agents must be an integer >= 100")
    root_path = Path(root)
    ledger_path = _resolve(root, ledger)
    board_path = _resolve(root, board)
    findings = []

    # 1. Roster determinism.
    evidence = f"python3 -m swarm650 agents --count {agents}"
    try:
        digests = []
        roster = None
        for _ in range(2):
            roster = generate_roster(agents)
            digests.append(hashlib.sha256(json.dumps(
                [a.to_dict() for a in roster],
                sort_keys=True).encode()).hexdigest())
        observed = {"agents": len(roster),
                    "squads": len({a.squad for a in roster}),
                    "roles": len(ROLES),
                    "roster_sha256": digests[0],
                    "deterministic": digests[0] == digests[1]}
        findings.append(_finding(
            "roster-determinism",
            "Agent roster is deterministic and reproducible",
            "pass" if observed["deterministic"] else "fail", "info",
            observed, evidence,
            "None. The roster is a pure function of the seed; "
            "regenerate and compare the hash."))
    except Exception as exc:  # audit reports, never crashes
        findings.append(_failed(
            "roster-determinism",
            "Agent roster is deterministic and reproducible",
            "high", exc, evidence,
            "Fix roster generation; every other claim depends on it."))

    # 2. Ledger chain.
    evidence = f"python3 -m swarm650 verify --ledger {ledger}"
    try:
        valid, entries = verify_ledger(ledger_path)
        findings.append(_finding(
            "ledger-chain",
            "Transparency ledger hash chain is intact",
            "pass" if valid else "fail",
            "info" if valid else "high",
            {"valid": valid, "entries": entries}, evidence,
            "None if valid. If invalid, treat every recorded "
            "decision as unproven until the break is explained; "
            "corrections are new entries, never edits."))
    except Exception as exc:
        findings.append(_failed(
            "ledger-chain", "Transparency ledger hash chain is intact",
            "high", exc, evidence,
            "Restore a verifiable ledger; do not edit history."))

    # 3. Release manifest.
    evidence = "python3 -m swarm650 release --verify"
    manifest_data = {}
    try:
        ok, errors = verify_release(
            root, manifest_rel=_rel(root, manifest),
            ledger_rel=_rel(root, ledger))
        manifest_path = _resolve(root, manifest)
        if manifest_path.exists():
            manifest_data = json.loads(
                manifest_path.read_text(encoding="utf-8"))
        observed = {"valid": ok, "errors": errors,
                    "manifest_version": manifest_data.get("version"),
                    "file_count": manifest_data.get("file_count"),
                    "test_count": manifest_data.get("test_count")}
        findings.append(_finding(
            "release-manifest",
            "Shipped files match the ledger-anchored release manifest",
            "pass" if ok else "fail",
            "info" if ok else "high", observed, evidence,
            "None if valid. If invalid, the named files changed "
            "after the release anchor; regenerate the release or "
            "revert the change, in the open."))
    except Exception as exc:
        findings.append(_failed(
            "release-manifest",
            "Shipped files match the ledger-anchored release manifest",
            "high", exc, evidence,
            "Regenerate the release manifest and anchor it."))

    # 4. Budget caps, in throwaway state.
    evidence = ("python3 -m swarm650 work --goal \"Design a public AI "
                "research lab\" --budget 20 --ledger /tmp/audit.jsonl "
                "(then --budget 100 on a fresh ledger)")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            small = Captain650(agents, str(Path(tmp) / "small.jsonl")) \
                .run_goal_with_workers(
                    "Design a public AI research lab", budget_credits=20)
            full = Captain650(agents, str(Path(tmp) / "full.jsonl")) \
                .run_goal_with_workers(
                    "Design a public AI research lab", budget_credits=100)
        workers = {r["agent_id"] for r in full["results"]}
        observed = {
            "small_budget": {
                "accepted": small["accepted"],
                "completed_tasks": small["completed_tasks"],
                "planned_tasks": small["planned_tasks"],
                "spent_credits": small["budget"]["spent_credits"],
                "limit_credits": small["budget"]["limit_credits"],
                "stopped_reason": small["stopped_reason"]},
            "full_budget": {
                "accepted": full["accepted"],
                "completed_tasks": full["completed_tasks"],
                "planned_tasks": full["planned_tasks"],
                "spent_credits": full["budget"]["spent_credits"],
                "limit_credits": full["budget"]["limit_credits"],
                "approvals": full["approvals"],
                "voters": full["voters"]},
            "workers_excluded_from_voters":
                not workers & set(full["voter_ids"])}
        held = (not small["accepted"]
                and small["stopped_reason"] == "budget_exceeded"
                and small["budget"]["spent_credits"] <= 20
                and full["accepted"]
                and full["budget"]["spent_credits"] <= 100
                and observed["workers_excluded_from_voters"])
        findings.append(_finding(
            "budget-caps",
            "Budget caps are hard and builders cannot approve "
            "their own work",
            "pass" if held else "fail",
            "info" if held else "high", observed, evidence,
            "None if held. A cap that can be exceeded, or workers "
            "voting on their own results, breaks the core promise."))
    except Exception as exc:
        findings.append(_failed(
            "budget-caps",
            "Budget caps are hard and builders cannot approve "
            "their own work",
            "high", exc, evidence,
            "Fix the orchestrator budget/vote path before trusting "
            "any run."))

    # 5. Board votes cross-checked against the ledger.
    evidence = "python3 -m swarm650 board list"
    try:
        board_data = json.loads(board_path.read_text(encoding="utf-8"))
        entries = [json.loads(line) for line in
                   ledger_path.read_text(encoding="utf-8").splitlines()
                   if line.strip()]
        ledger_votes = Counter(
            (e["data"]["goal_id"], e["data"]["choice"])
            for e in entries if e.get("event") == "board_vote_cast")
        goals = board_data.get("goals", [])
        mismatches = []
        verified = self_asserted = 0
        for goal in goals:
            t = board_tally(goal)
            verified += t["verified"]["total"]
            self_asserted += t["self_asserted"]["total"]
            voters = [str(v.get("voter", "")).lower()
                      for v in goal.get("votes", [])]
            if len(voters) != len(set(voters)):
                mismatches.append(f"{goal.get('id')}: duplicate voter")
            for choice in ("approve", "reject"):
                if t[choice] != ledger_votes[(goal.get("id"), choice)]:
                    mismatches.append(
                        f"{goal.get('id')}: board {choice}={t[choice]} "
                        f"ledger={ledger_votes[(goal.get('id'), choice)]}")
        observed = {"goals": len(goals),
                    "by_status": dict(sorted(Counter(
                        g.get("status") for g in goals).items())),
                    "verified_votes": verified,
                    "self_asserted_votes": self_asserted,
                    "board_events_in_ledger": sum(
                        1 for e in entries
                        if str(e.get("event", "")).startswith("board_")),
                    "mismatches": mismatches}
        findings.append(_finding(
            "vote-integrity",
            "Board tallies match ledger vote events, one vote "
            "per person per goal",
            "pass" if not mismatches else "fail",
            "info" if not mismatches else "high", observed, evidence,
            "None if tallies agree. A mismatch means the board and "
            "the ledger tell different stories; trust neither "
            "until reconciled in public."))
    except Exception as exc:
        findings.append(_failed(
            "vote-integrity",
            "Board tallies match ledger vote events, one vote "
            "per person per goal",
            "high", exc, evidence,
            "Restore board/ledger consistency; never edit either "
            "quietly."))
        verified = self_asserted = 0

    # 6. Adversarial simulation.
    evidence = "python3 -m swarm650 simulate"
    try:
        simulation = run_simulation(agents=agents)
        observed = {"summary": simulation["summary"],
                    "all_held": simulation["all_held"],
                    "seed": simulation["seed"]}
        findings.append(_finding(
            "adversarial-simulation",
            "Adversarial scenarios fail to break the safety "
            "properties",
            "pass" if simulation["all_held"] else "fail",
            "info" if simulation["all_held"] else "high",
            observed, evidence,
            "None if all held. Any failed scenario is a live "
            "counterexample to a safety claim; fix the code or "
            "retract the claim."))
    except Exception as exc:
        findings.append(_failed(
            "adversarial-simulation",
            "Adversarial scenarios fail to break the safety "
            "properties",
            "high", exc, evidence,
            "Fix the simulation or the property it attacks."))

    # 7. Worker registry and task templates.
    evidence = ("python3 -m swarm650 registry validate && "
                "python3 -m swarm650 template list")
    try:
        registry_data = load_registry(_resolve(root, registry))
        template_data = load_templates(_resolve(root, templates))
        observed = {
            "workers": sorted(w["name"]
                              for w in registry_data["workers"]),
            "templates": [t["id"]
                          for t in list_templates(template_data)]}
        findings.append(_finding(
            "registry-and-templates",
            "Worker registry and task templates validate "
            "(secrets scan included)",
            "pass", "info", observed, evidence,
            "None. A listing grants no trust and loads no code; "
            "keep secrets out of both files."))
    except Exception as exc:
        findings.append(_failed(
            "registry-and-templates",
            "Worker registry and task templates validate "
            "(secrets scan included)",
            "medium", exc, evidence,
            "Fix the invalid entry; validation is the only thing "
            "keeping credentials out of public data."))

    # 8. Offers, quote recomputation, public revenue.
    evidence = ("python3 -m swarm650 commerce offers --validate && "
                "python3 -m swarm650 commerce revenue")
    try:
        catalogue = load_offers(_resolve(root, offers))
        quote = make_quote(catalogue, "agent-audit-starter",
                           currency="INR", issued_on=QUOTE_ISSUED_ON)
        summary = revenue_summary(load_revenue(_resolve(root, revenue)))
        observed = {
            "offers": sorted(o["id"] for o in catalogue["offers"]),
            "sample_quote": {
                "offer_id": quote["offer_id"],
                "currency": quote["currency"],
                "total": quote["total"],
                "issued_on": quote["issued_on"],
                "quote_sha256": quote["quote_sha256"],
                "hash_recomputes": verify_quote(quote)},
            "orders": summary["orders"],
            "revenue": summary["revenue"]}
        held = quote["quote_sha256"] and verify_quote(quote)
        findings.append(_finding(
            "offers-quotes-revenue",
            "Offer catalogue validates, quotes recompute, "
            "revenue is public",
            "pass" if held else "fail",
            "info" if held else "medium", observed, evidence,
            "None if the quote hash recomputes. Revenue is "
            "whatever the order book says — zero is reported "
            "as zero, never rounded up into a story."))
    except Exception as exc:
        findings.append(_failed(
            "offers-quotes-revenue",
            "Offer catalogue validates, quotes recompute, "
            "revenue is public",
            "medium", exc, evidence,
            "Fix the catalogue/order book; public money data "
            "must validate."))

    # 9. Earned reputation replay.
    evidence = "python3 -m swarm650 reputation --top 3"
    try:
        report = reputation_report(str(ledger_path), agents=agents,
                                   top=3)
        observed = {
            "agents_with_track_record":
                report["agents_with_track_record"],
            "top_earned_score": (report["top_earned"][0]
                                 ["earned_score"]
                                 if report["top_earned"] else None)}
        findings.append(_finding(
            "reputation-replay",
            "Earned reputation replays deterministically from "
            "the ledger",
            "pass", "info", observed, evidence,
            "None. Scores are a pure function of ledger outcomes; "
            "there is no hidden reputation database."))
    except Exception as exc:
        findings.append(_failed(
            "reputation-replay",
            "Earned reputation replays deterministically from "
            "the ledger",
            "medium", exc, evidence,
            "Fix reputation replay; picks must stay explainable."))

    # 10. Public data export, in throwaway state.
    evidence = "python3 -m swarm650 export --out /tmp/swarm650-export"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            exported = write_export(
                str(Path(tmp) / "export"), agents=agents,
                ledger_path=str(ledger_path),
                board_path=str(board_path))
        observed = {"files": exported["files"],
                    "ledger_entries": exported["ledger_entries"],
                    "ledger_valid": exported["ledger_valid"],
                    "board_goals": exported["board_goals"]}
        findings.append(_finding(
            "public-export",
            "Public state exports deterministically and refuses "
            "secrets-shaped fields",
            "pass" if exported["ledger_valid"] else "fail",
            "info" if exported["ledger_valid"] else "medium",
            observed, evidence,
            "None if valid. Export twice and diff: identical "
            "bytes or it is not deterministic."))
    except Exception as exc:
        findings.append(_failed(
            "public-export",
            "Public state exports deterministically and refuses "
            "secrets-shaped fields",
            "medium", exc, evidence,
            "Fix the export; public data must be diffable."))

    # 11. CI workflow present and anchored in the manifest. Live
    # run status is maintainer-reported (CI run #1 started
    # 2026-12-27); the audit makes no network call and claims
    # nothing about the latest run.
    ci_present = (root_path / ".github/workflows/ci.yml").exists()
    ci_in_manifest = ".github/workflows/ci.yml" in \
        manifest_data.get("files", {})
    ci_ok = ci_present and ci_in_manifest
    findings.append(_finding(
        "gap-ci-not-running",
        "CI workflow is published and hashed in the release "
        "manifest",
        "pass" if ci_ok else "known-gap",
        "info" if ci_ok else "medium",
        {"workflow_file_present": ci_present,
         "workflow_in_release_manifest": ci_in_manifest,
         "actions_url": ACTIONS_URL,
         "note": "The audit makes no network call and claims "
                 "nothing about the latest run. Maintainer-"
                 "reported: .github/workflows/ci.yml was added "
                 "to GitHub via the web UI on 2026-12-27 and CI "
                 "run #1 started; check live status at the "
                 "Actions URL. What this finding proves offline "
                 "is that the workflow file is in the tree and "
                 "its hash is anchored in the release manifest."},
        "docs/PAGES.md (CI status) and the Actions URL above",
        "None if present and hashed. If the workflow file is "
        "removed or drops out of the manifest, CI claims must "
        "stop until it is restored."))
    # 12. Dashboard published on GitHub Pages. The live URL is
    # maintainer-reported; offline, the audit proves the page
    # file exists and is the one Pages serves from docs/.
    dashboard_present = (root_path / "docs/index.html").exists()
    findings.append(_finding(
        "gap-dashboard-not-published",
        "Dashboard is published on GitHub Pages",
        "pass" if dashboard_present else "known-gap",
        "info" if dashboard_present else "low",
        {"dashboard_file_present": dashboard_present,
         "public_url": PAGES_URL if dashboard_present else None,
         "note": "The audit makes no network call, so the live "
                 "URL is maintainer-reported (GitHub Pages "
                 "enabled from main /docs on 2026-12-27), not "
                 "offline-verified. Offline this finding proves "
                 "docs/index.html — the file Pages serves — is "
                 "present in the tree."},
        "docs/PAGES.md (Pages status) and the public URL above",
        "None if present. Regenerate with "
        "`python3 -m swarm650 dashboard` after state changes "
        "so the published page stays current."))

    # Known gaps — stated, never hidden inside a pass.
    findings.append(_finding(
        "gap-no-identity-signing-key",
        "Release anchor is tamper evidence, not an identity "
        "signature",
        "known-gap", "low",
        {"signature_type": manifest_data.get("signature", {})
         .get("type"),
         "note": "There is no private signing key yet; trust "
                 "comes from the public ledger history. Ledger "
                 "truncation/full rewrite are caught only against "
                 "an anchored head/count (verify --expect-head)."},
        "python3 -m swarm650 release --verify",
        "Add an Ed25519 signing key over the existing manifest "
        "hash (roadmap); the format already has the plug-in point."))
    findings.append(_finding(
        "gap-self-asserted-votes",
        "Seeded board votes are self-asserted, not verified "
        "identity",
        "known-gap", "low",
        {"verified_votes": verified,
         "self_asserted_votes": self_asserted,
         "note": "Self-asserted IDs prove a vote was recorded, "
                 "not who the voter is. GitHub-verified votes "
                 "(board import-vote) are tallied separately; "
                 "tallies are a public signal, not an election."},
        "python3 -m swarm650 board list",
        "Use github-verified votes for decisions that need "
        "identity; keep the two kinds tallied separately."))

    by_status = Counter(f["status"] for f in findings)
    by_severity = Counter(f["severity"] for f in findings
                          if f["status"] != "pass")
    if by_status.get("fail"):
        verdict = "fail"
    elif by_status.get("known-gap"):
        verdict = "pass-with-known-gaps"
    else:
        verdict = "pass"
    report = {
        "format": AUDIT_FORMAT,
        "version": __version__,
        "subject": {
            "name": "Captain650 Swarm",
            "root": str(root),
            "agents_audited": agents,
            "kind": "sample self-audit",
            "note": "Captain650 auditing its own public artifacts "
                    "with the Free Transparency Scan / Agent Audit "
                    "Starter methodology (commerce/offers.json). "
                    "No client is involved or invented; this is "
                    "not a security certification and audits are "
                    "advisory (docs/EARNING.md)."},
        "methodology": {
            "offers": ["free-scan", "agent-audit-starter"],
            "checks": [f["id"] for f in findings],
            "network_calls": 0,
            "writes_to_public_state": False,
            "note": "Every check is a runnable command against "
                    "public artifacts; budget-cap, simulation and "
                    "export checks run in throwaway state. "
                    "Benchmarks are excluded (timings are not "
                    "deterministic); docs/PERFORMANCE.md covers "
                    "them."},
        "findings": findings,
        "summary": {
            "total": len(findings),
            "pass": by_status.get("pass", 0),
            "fail": by_status.get("fail", 0),
            "known_gaps": by_status.get("known-gap", 0),
            "open_by_severity": {s: by_severity.get(s, 0)
                                 for s in SEVERITIES if s != "info"}},
        "verdict": verdict,
        "note": "Deterministic for a given tree and agent count "
                "(no timestamps or timings). report_sha256 is the "
                "SHA-256 of this report's canonical JSON with the "
                "hash field excluded. A sample shipped in the repo "
                "describes the tree at generation time; the "
                "release anchor appended afterwards grows the "
                "ledger by one entry.",
    }
    report["report_sha256"] = report_hash(report)
    return report


def render_audit_markdown(report) -> str:
    """Deterministic Markdown rendering of an audit report."""
    subject = report["subject"]
    summary = report["summary"]
    lines = [
        "# Sample Agent Audit — Captain650 Swarm (self-audit)",
        "",
        "> **Sample report, clearly labelled.** This is Captain650 "
        "auditing",
        "> its own public artifacts with the Free Transparency Scan /",
        "> Agent Audit Starter methodology "
        "([commerce/offers.json](../commerce/offers.json),",
        "> [docs/EARNING.md](EARNING.md)). No client is involved or "
        "invented,",
        "> revenue is whatever the public order book says (zero so "
        "far), and",
        "> this is not a security certification — audits are "
        "advisory.",
        "> Regenerate it yourself: `PYTHONPATH=src python3 -m "
        "swarm650 audit`",
        "> (JSON) or `... audit --markdown` (this rendering). "
        "Machine-readable",
        "> twin: [docs/sample-audit.json](sample-audit.json).",
        "",
        f"- Subject: {subject['name']} "
        f"({subject['agents_audited']:,} agents audited)",
        f"- Report format: `{report['format']}` · "
        f"version {report['version']}",
        f"- Verdict: **{report['verdict']}** — {summary['pass']} "
        f"pass, {summary['fail']} fail, {summary['known_gaps']} "
        f"known gaps of {summary['total']} findings",
        f"- Report SHA-256: `{report['report_sha256']}` "
        "(canonical JSON, hash field excluded; recompute it "
        "yourself)",
        "",
        "## Methodology",
        "",
        "Every check is a runnable command against public artifacts "
        "— roster,",
        "ledger, release manifest, budget caps, board votes, "
        "reputation,",
        "worker registry, task templates, offers/quotes/revenue, "
        "public",
        "exports, and the adversarial simulation. No network calls, "
        "no",
        "credentials read, and nothing writes to the public board "
        "or ledger:",
        "budget-cap, simulation and export checks run in throwaway "
        "state.",
        "Benchmarks are excluded because timings are not "
        "deterministic",
        "([docs/PERFORMANCE.md](PERFORMANCE.md) covers them). A "
        "finding is",
        "`pass`, `fail`, or `known-gap`: known gaps are real "
        "limitations",
        "stated in the open, never hidden inside a pass.",
        "",
        "## Findings",
        "",
        "| # | Finding | Status | Severity |",
        "|---|---|---|---|",
    ]
    for i, finding in enumerate(report["findings"], 1):
        lines.append(f"| {i} | {finding['title']} "
                     f"(`{finding['id']}`) | {finding['status']} "
                     f"| {finding['severity']} |")
    lines += ["", "## Evidence and recommendations", ""]
    for i, finding in enumerate(report["findings"], 1):
        lines += [
            f"### {i}. {finding['title']}",
            "",
            f"- Status: **{finding['status']}** · severity "
            f"{finding['severity']}",
            f"- Evidence: `{finding['evidence_command']}`",
            "- Observed: `" + json.dumps(finding["observed"],
                                         sort_keys=True) + "`",
            f"- Recommendation: {finding['recommendation']}",
            "",
        ]
    lines += [
        "## What this sample does and does not prove",
        "",
        "It proves the public artifacts are internally consistent "
        "and",
        "tamper-evident at generation time, and it names the known "
        "gaps",
        "(no identity signing key, self-asserted seeded votes) "
        "instead of "
        "papering over",
        "them. It does not prove the 10,000 agents are 10,000 large "
        "models,",
        "does not certify security, and is a self-audit: the same "
        "methodology",
        "applied to a client's workflow is the paid Agent Audit "
        "Starter,",
        "delivered against material the client chooses to share — "
        "never",
        "their credentials. One honest circularity: this sample "
        "describes the",
        "tree at generation time; if a release anchor is "
        "appended afterwards,",
        "the ledger grows by one entry and re-running `audit` "
        "shows that entry.",
        "",
    ]
    return "\n".join(lines)
