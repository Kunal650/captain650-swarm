"""Generate the public Captain650 Swarm dashboard (v0.2; board v0.5,
reputation v0.6; benchmark/export pointers v0.8; worker registry and
task templates v0.9; adversarial simulation v1.1; earning engine
v1.2; sample self-audit and outreach kit v1.3).

Zero dependencies: reads the deterministic roster and the hash-chained
transparency ledger, verifies the chain, and emits one self-contained
HTML file anyone can open or host (e.g. GitHub Pages from docs/).
"""
import html
import json
from collections import Counter
from pathlib import Path

from .agents import ROLES, generate_roster
from .board import tally as board_tally
from .commerce import (DEFAULT_OFFERS, DEFAULT_REVENUE, list_offers,
                       load_offers, load_revenue, revenue_summary)
from .ledger import verify
from .registry import DEFAULT_REGISTRY, load_registry
from .reputation import earned_scores
from .templates import DEFAULT_TEMPLATES, list_templates, load_templates


def _ledger_entries(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def render_dashboard(agents=10000, ledger="transparency/ledger.jsonl",
                     board="board/tasks.json",
                     registry=DEFAULT_REGISTRY,
                     templates=DEFAULT_TEMPLATES,
                     offers=DEFAULT_OFFERS,
                     revenue=DEFAULT_REVENUE):
    roster = generate_roster(agents)
    entries = _ledger_entries(ledger)
    valid, count = verify(ledger) if Path(ledger).exists() else (False, 0)
    roles = Counter(a.role for a in roster)
    squads = len({a.squad for a in roster})
    assignments = [e for e in entries if e.get("event") == "task_assigned"]
    decision = next((e for e in reversed(entries)
                     if e.get("event") in ("decision", "goal_decided")), None)

    role_rows = "".join(
        f"<tr><td>{html.escape(r)}</td><td>{roles.get(r, 0):,}</td></tr>"
        for r in ROLES)
    assign_rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            html.escape(str(e["data"].get("agent", ""))),
            html.escape(str(e["data"].get("role", ""))),
            html.escape(str(e["data"].get("squad", ""))),
            html.escape(str(e["data"].get("title", ""))))
        for e in assignments) or "<tr><td colspan=4>No assignments yet</td></tr>"
    ledger_rows = "".join(
        "<tr><td>{}</td><td>{}</td><td class=mono>{}…</td></tr>".format(
            e.get("seq", ""), html.escape(str(e.get("event", ""))),
            html.escape(str(e.get("hash", ""))[:16]))
        for e in entries) or "<tr><td colspan=3>Ledger is empty</td></tr>"
    verdict = "✅ chain valid" if valid else "⚠️ chain not verified"
    decision_html = ""
    if decision:
        decision_html = ("<section><h2>Latest decision</h2><pre>"
                         + html.escape(json.dumps(decision["data"], indent=2))
                         + "</pre></section>")

    board_path = Path(board)
    goals = []
    if board_path.exists() and board_path.stat().st_size:
        goals = json.loads(board_path.read_text()).get("goals", [])
    def _board_row(g):
        notes = g.get("notes") or []
        note_html = ("<br><small>Latest note: {}</small>".format(
            html.escape(str(notes[-1].get("text", "")))) if notes else "")
        t = board_tally(g)
        return ("<tr><td class=mono>{}</td><td>{}{}</td><td>{}</td>"
                "<td>{} approve / {} reject<br><small>{} github-verified"
                " / {} self-asserted</small></td><td>{}</td></tr>").format(
            html.escape(str(g.get("id", ""))),
            html.escape(str(g.get("title", ""))), note_html,
            html.escape(str(g.get("status", ""))),
            t["approve"], t["reject"],
            t["verified"]["total"], t["self_asserted"]["total"],
            html.escape(str(g.get("proposer", ""))))
    board_rows = "".join(_board_row(g) for g in goals) or \
        "<tr><td colspan=5>No goals on the board yet</td></tr>"

    seeded = {a.id: a.reputation for a in roster}
    earned = sorted(earned_scores(entries).items(),
                    key=lambda kv: (-kv[1]["score"], kv[0]))[:10]
    reputation_rows = "".join(
        "<tr><td class=mono>{}</td><td>{}</td><td>{}</td>"
        "<td>{} accepted / {} not accepted / {} rejected over cap</td>"
        "</tr>".format(
            html.escape(aid), seeded.get(aid, ""), s["score"],
            s["accepted"], s["completed_not_accepted"],
            s["rejected_over_cap"])
        for aid, s in earned) or \
        "<tr><td colspan=4>No earned reputation yet</td></tr>"

    try:
        registry_workers = sorted(
            load_registry(registry)["workers"], key=lambda w: w["name"])
    except (ValueError, OSError):
        registry_workers = []
    registry_rows = "".join(
        "<tr><td class=mono>{}</td><td>{}</td><td>{}</td><td>{}</td>"
        "<td>{}</td></tr>".format(
            html.escape(w["name"]), html.escape(w["kind"]),
            html.escape(", ".join(w["capabilities"])),
            html.escape(w["endpoint_policy"]["network"]),
            html.escape(w["maintainer"]))
        for w in registry_workers) or \
        "<tr><td colspan=5>No registered workers</td></tr>"
    try:
        template_summaries = list_templates(load_templates(templates))
    except (ValueError, OSError):
        template_summaries = []
    template_rows = "".join(
        "<tr><td class=mono>{}</td><td>{} (v{})</td><td>{}</td>"
        "<td>{} steps</td><td>{} credits suggested</td></tr>".format(
            html.escape(t["id"]), html.escape(t["title"]), t["version"],
            html.escape(" → ".join(t["roles"])), t["steps"],
            t["suggested_credits"])
        for t in template_summaries) or \
        "<tr><td colspan=5>No task templates</td></tr>"

    try:
        offer_summaries = list_offers(load_offers(offers))
    except (ValueError, OSError):
        offer_summaries = []
    def _price(o, currency):
        value = o["prices"][currency]
        if value is None:
            return "sponsor-chosen"
        symbol = "₹" if currency == "INR" else "$"
        suffix = "/mo" if o["billing"] == "monthly" else ""
        return f"{symbol}{value:,}{suffix}"
    offer_rows = "".join(
        "<tr><td class=mono>{}</td><td>{}</td><td>{}</td><td>{}</td>"
        "<td>{}</td></tr>".format(
            html.escape(o["id"]), html.escape(o["name"]),
            html.escape(_price(o, "INR")), html.escape(_price(o, "USD")),
            html.escape(o["turnaround"]))
        for o in offer_summaries) or \
        "<tr><td colspan=5>No offers</td></tr>"
    try:
        summary = revenue_summary(load_revenue(revenue))
    except (ValueError, OSError):
        summary = None
    if summary is None:
        revenue_html = "<p>Revenue ledger unavailable.</p>"
    else:
        rev = summary["revenue"]
        revenue_html = (
            "<p>Public revenue, computed from the order book "
            "(<span class=\"mono\">commerce/revenue-ledger.json</span>, "
            "<span class=\"mono\">python3 -m swarm650 commerce "
            "revenue</span>): <b>{} orders</b> · INR gross ₹{:,} / "
            "refunds ₹{:,} / net ₹{:,} · USD gross ${:,} / refunds "
            "${:,} / net ${:,}. Zero means zero — no sales are "
            "claimed that are not recorded, and customers appear "
            "only as a salted hash.</p>").format(
            summary["orders"],
            rev["INR"]["gross"], rev["INR"]["refunds"],
            rev["INR"]["net"],
            rev["USD"]["gross"], rev["USD"]["refunds"],
            rev["USD"]["net"])

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Captain650 Swarm — Public Dashboard</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:880px;padding:0 1rem;line-height:1.5}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:1rem}}
.card{{border:1px solid #ddd;border-radius:12px;padding:1rem}}
.card b{{font-size:1.8rem;display:block}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #eee;padding:.4rem;text-align:left}}
.mono{{font-family:ui-monospace,monospace}}pre{{background:#f6f6f6;padding:1rem;border-radius:8px;overflow:auto}}
</style></head><body>
<h1>🛰️ Captain650 Swarm</h1>
<p>Open-source, fully transparent orchestration for 10,000 AI agents.
Captain650 is the boss; every goal, assignment and decision is recorded in a
public hash-chained ledger anyone can verify.</p>
<div class="cards">
<div class="card"><b>{len(roster):,}</b>registered agents</div>
<div class="card"><b>{squads}</b>squads × 100</div>
<div class="card"><b>{len(ROLES)}</b>specialist roles</div>
<div class="card"><b>{count}</b>ledger entries<br>{verdict}</div>
</div>
<section><h2>Agents by role</h2><table>{role_rows}</table></section>
<section><h2>Task assignments</h2>
<table><tr><th>Agent</th><th>Role</th><th>Squad</th><th>Task</th></tr>{assign_rows}</table></section>
{decision_html}
<section><h2>Community task board</h2>
<p>Public goals, public votes. Anyone can propose a goal
(<span class="mono">python3 -m swarm650 board propose</span>) and vote;
Captain650 closes voting (quorum 3, strict majority) and dispatches
accepted goals. Votes come in two kinds, tallied separately:
github-verified (bound to the GitHub username on the PR that cast the
vote) and self-asserted (a typed ID, not verified identity). Every
vote is in the ledger below.</p>
<table><tr><th>ID</th><th>Goal</th><th>Status</th><th>Votes</th><th>Proposer</th></tr>{board_rows}</table></section>
<section><h2>Earned reputation</h2>
<p>Agents start with a deterministic seeded score. Once an agent has
worker outcomes in the ledger, its score is earned from those outcomes
only — replayable by anyone from the public ledger
(<span class="mono">python3 -m swarm650 reputation</span>). Formula and
full table: <span class="mono">src/swarm650/reputation.py</span>.</p>
<table><tr><th>Agent</th><th>Seeded</th><th>Earned</th><th>Outcomes</th></tr>{reputation_rows}</table></section>
<section><h2>Benchmarks and public data exports</h2>
<p>Scale proof, not adjectives: <span class="mono">python3 -m swarm650
benchmark</span> measures roster generation for all 10,000 agents,
ledger verification throughput, 1,000 mock tasks dispatched under a
hard budget cap, and reputation replay — deterministic work, honest
wall-clock timings, JSON output (methodology and an example run:
<span class="mono">docs/PERFORMANCE.md</span>). And
<span class="mono">python3 -m swarm650 export --out /tmp/swarm650-export</span>
writes this public state — roster summary, board with tallies, ledger
summary — as deterministic JSON + CSV anyone can diff, scanned for
secrets-shaped fields before writing.</p></section>
<section><h2>Worker registry and task templates</h2>
<p>The public worker registry (<span class="mono">registry/workers.json</span>,
<span class="mono">python3 -m swarm650 registry list</span>) describes
worker adapters — capabilities, roles, cost model, endpoint policy,
maintainer. A listing grants no trust and loads no code; selection
(<span class="mono">registry select</span>) respects the budget cap
and loopback policy, and both are enforced again at run time.
Task templates (<span class="mono">templates/tasks.json</span>,
<span class="mono">python3 -m swarm650 template list</span>) are
versioned public plans; running one records a
<span class="mono">template_instantiated</span> event in the ledger
below before the run starts.</p>
<table><tr><th>Worker</th><th>Kind</th><th>Capabilities</th><th>Network</th><th>Maintainer</th></tr>{registry_rows}</table>
<table><tr><th>Template</th><th>Title</th><th>Role sequence</th><th>Steps</th><th>Budget guidance</th></tr>{template_rows}</table></section>
<section><h2>Adversarial simulation</h2>
<p>Safety claims, attacked on purpose: <span class="mono">python3 -m
swarm650 simulate</span> runs 15 deterministic scenarios against
throwaway state — overcharging and crashing workers, budget
exhaustion, tied and below-quorum votes, duplicate votes and PR
imports, secrets smuggled into the worker registry, and ledger
editing, reordering, truncation and full-history rewriting — and
reports expected vs observed for each. The public board and ledger
are never touched. Honest limit, stated in the output: truncation
and a full rewrite with fresh hashes are invisible to the chain
alone and are caught only against an anchored head hash / entry
count (<span class="mono">verify --expect-head HASH
--expect-entries N</span>). Methodology and an actual run:
<span class="mono">docs/SIMULATION.md</span>.</p></section>
<section><h2>Earning engine: offers and public revenue</h2>
<p>The open-source core is free (MIT); what is sold is Captain650's
service — transparent AI-agent audits and fixed-price swarm work
packs for indie hackers and small teams, India-first INR with a
global USD price (<span class="mono">commerce/offers.json</span>,
<span class="mono">python3 -m swarm650 commerce offers</span>).
A quote (<span class="mono">commerce quote --offer ID</span>) is a
deterministic, hash-verifiable document — not a charge; no payment
is processed here and no card data is collected. Model, pricing
and honest risks: <span class="mono">docs/EARNING.md</span>;
launch plan: <span class="mono">docs/LAUNCH.md</span>.</p>
<table><tr><th>Offer</th><th>Name</th><th>INR</th><th>USD</th><th>Turnaround</th></tr>{offer_rows}</table>
{revenue_html}</section>
<section><h2>Sample audit and outreach kit</h2>
<p>Sellable proof, honestly labelled: Captain650 ran the Free
Transparency Scan / Agent Audit Starter methodology on this repo
itself and published the result —
<span class="mono">docs/SAMPLE_AUDIT.md</span> with its
machine-readable twin <span class="mono">docs/sample-audit.json</span>,
regenerable any time with <span class="mono">python3 -m swarm650
audit</span> (JSON) or <span class="mono">audit --markdown</span>.
No client is involved or invented, and the known gaps are named in
the report: CI is not running on GitHub yet, this dashboard has no
GitHub Pages URL yet, the release anchor is tamper evidence rather
than an identity signature, and the seeded board votes are
self-asserted. Launch drafts that follow the same rules — no fake
metrics, no guaranteed income, revenue stated as zero so far,
permission-based outreach only — live in
<span class="mono">docs/OUTREACH.md</span>; they are drafts, and
nothing has been posted or sent.</p></section>
<section><h2>Transparency ledger</h2>
<table><tr><th>#</th><th>Event</th><th>Hash</th></tr>{ledger_rows}</table>
<p>Verify it yourself: <span class="mono">PYTHONPATH=src python3 -m swarm650 verify</span></p></section>
<footer><p>MIT licensed · <a href="https://github.com/Kunal650/captain650-swarm">github.com/Kunal650/captain650-swarm</a>
· Honest scope: 10,000 lightweight registered agents, coordinated in the open —
not 10,000 large models running at once.</p></footer>
</body></html>
"""


def write_dashboard(out="docs/index.html", agents=10000,
                    ledger="transparency/ledger.jsonl",
                    board="board/tasks.json",
                    registry=DEFAULT_REGISTRY,
                    templates=DEFAULT_TEMPLATES,
                    offers=DEFAULT_OFFERS,
                    revenue=DEFAULT_REVENUE):
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_dashboard(agents, ledger, board,
                                  registry, templates,
                                  offers, revenue))
    return str(p)
