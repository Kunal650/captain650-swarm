"""Generate the public Captain650 Swarm landing page + dashboard.

History: dashboard v0.2; board v0.5; reputation v0.6; benchmark/export
pointers v0.8; worker registry and task templates v0.9; adversarial
simulation v1.1; earning engine v1.2; sample self-audit and outreach
kit v1.3; landing-page polish v1.4; client intake + delivery
runbook pointers v1.5; truth update v1.6 (Pages live, CI running,
launch issue #1, daily issue watch).

Zero dependencies: reads the deterministic roster, the hash-chained
transparency ledger, the community board, the offer catalogue, the
public revenue ledger and the published sample audit, and emits one
self-contained HTML file anyone can open or host. GitHub Pages
serves it live from docs/ at
https://kunal650.github.io/captain650-swarm/ (see docs/PAGES.md).

Honest-scope rules for this page, enforced by tests:
- the hero states plainly that the 10,000 agents are deterministic
  lightweight agents, not 10,000 LLMs;
- offers, revenue, the sample-audit verdict, board goals and ledger
  status are rendered from the same public files the CLI reads, so
  the page cannot claim numbers the repo does not back up (revenue
  at zero is rendered as zero);
- no JavaScript, no external assets, fonts or trackers: the only
  absolute URLs are github.com/Kunal650 links plus this page's own
  kunal650.github.io/captain650-swarm address;
- regeneration from the same repo state is byte-identical (no
  timestamps, no timings).
"""
import html
import json
from collections import Counter
from pathlib import Path

from . import __version__
from .agents import ROLES, generate_roster
from .board import tally as board_tally
from .commerce import (DEFAULT_OFFERS, DEFAULT_REVENUE, list_offers,
                       load_offers, load_revenue, revenue_summary)
from .ledger import verify
from .registry import DEFAULT_REGISTRY, load_registry
from .reputation import earned_scores
from .templates import DEFAULT_TEMPLATES, list_templates, load_templates

REPO_URL = "https://github.com/Kunal650/captain650-swarm"
JANATA_URL = "https://github.com/Kunal650/captain650-janata"
PAGES_URL = "https://kunal650.github.io/captain650-swarm/"
ACTIONS_URL = REPO_URL + "/actions"
LAUNCH_ISSUE_URL = REPO_URL + "/issues/1"
DEFAULT_SAMPLE_AUDIT = "docs/sample-audit.json"


def _ledger_entries(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def _load_sample_audit(path):
    """Published sample-audit summary, or None if unavailable/invalid.

    A missing or malformed sample renders as an explicit unavailable
    note rather than failing the whole page (same policy as the
    registry/templates/offers sections since v0.9/v1.2).
    """
    try:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
        summary = report["summary"]
        gaps = [f["title"] for f in report["findings"]
                if f.get("status") == "known-gap"]
        return {
            "verdict": str(report["verdict"]),
            "version": str(report.get("version", "")),
            "total": int(summary["total"]),
            "pass": int(summary["pass"]),
            "fail": int(summary["fail"]),
            "known_gaps": int(summary["known_gaps"]),
            "gap_titles": gaps,
            "report_sha256": str(report.get("report_sha256", "")),
        }
    except (ValueError, OSError, KeyError, TypeError):
        return None


def render_dashboard(agents=10000, ledger="transparency/ledger.jsonl",
                     board="board/tasks.json",
                     registry=DEFAULT_REGISTRY,
                     templates=DEFAULT_TEMPLATES,
                     offers=DEFAULT_OFFERS,
                     revenue=DEFAULT_REVENUE,
                     sample_audit=DEFAULT_SAMPLE_AUDIT):
    roster = generate_roster(agents)
    entries = _ledger_entries(ledger)
    valid, count = verify(ledger) if Path(ledger).exists() else (False, 0)
    roles = Counter(a.role for a in roster)
    squads = len({a.squad for a in roster})
    assignments = [e for e in entries if e.get("event") == "task_assigned"]
    decision = next((e for e in reversed(entries)
                     if e.get("event") in ("decision", "goal_decided")), None)
    head_hash = str(entries[-1].get("hash", "")) if entries else ""

    role_rows = "".join(
        f'<tr><th scope="row">{html.escape(r)}</th>'
        f"<td>{roles.get(r, 0):,}</td></tr>"
        for r in ROLES)
    assign_rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            html.escape(str(e["data"].get("agent", ""))),
            html.escape(str(e["data"].get("role", ""))),
            html.escape(str(e["data"].get("squad", ""))),
            html.escape(str(e["data"].get("title", ""))))
        for e in assignments) or \
        '<tr><td colspan="4">No assignments yet</td></tr>'
    ledger_rows = "".join(
        '<tr><td>{}</td><td>{}</td><td class="mono">{}…</td></tr>'.format(
            e.get("seq", ""), html.escape(str(e.get("event", ""))),
            html.escape(str(e.get("hash", ""))[:16]))
        for e in entries) or \
        '<tr><td colspan="3">Ledger is empty</td></tr>'
    verdict = "chain valid" if valid else "chain not verified"
    decision_html = ""
    if decision:
        decision_html = (
            '<section aria-labelledby="decision-h">'
            '<h3 id="decision-h">Latest decision</h3><pre>'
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
        return ('<tr><td class="mono">{}</td><td>{}{}</td><td>{}</td>'
                "<td>{} approve / {} reject<br><small>{} github-verified"
                " / {} self-asserted</small></td><td>{}</td></tr>").format(
            html.escape(str(g.get("id", ""))),
            html.escape(str(g.get("title", ""))), note_html,
            html.escape(str(g.get("status", ""))),
            t["approve"], t["reject"],
            t["verified"]["total"], t["self_asserted"]["total"],
            html.escape(str(g.get("proposer", ""))))
    board_rows = "".join(_board_row(g) for g in goals) or \
        '<tr><td colspan="5">No goals on the board yet</td></tr>'

    seeded = {a.id: a.reputation for a in roster}
    earned = sorted(earned_scores(entries).items(),
                    key=lambda kv: (-kv[1]["score"], kv[0]))[:10]
    reputation_rows = "".join(
        '<tr><td class="mono">{}</td><td>{}</td><td>{}</td>'
        "<td>{} accepted / {} not accepted / {} rejected over cap</td>"
        "</tr>".format(
            html.escape(aid), seeded.get(aid, ""), s["score"],
            s["accepted"], s["completed_not_accepted"],
            s["rejected_over_cap"])
        for aid, s in earned) or \
        '<tr><td colspan="4">No earned reputation yet</td></tr>'

    try:
        registry_workers = sorted(
            load_registry(registry)["workers"], key=lambda w: w["name"])
    except (ValueError, OSError):
        registry_workers = []
    registry_rows = "".join(
        '<tr><td class="mono">{}</td><td>{}</td><td>{}</td><td>{}</td>'
        "<td>{}</td></tr>".format(
            html.escape(w["name"]), html.escape(w["kind"]),
            html.escape(", ".join(w["capabilities"])),
            html.escape(w["endpoint_policy"]["network"]),
            html.escape(w["maintainer"]))
        for w in registry_workers) or \
        '<tr><td colspan="5">No registered workers</td></tr>'
    try:
        template_summaries = list_templates(load_templates(templates))
    except (ValueError, OSError):
        template_summaries = []
    template_rows = "".join(
        '<tr><td class="mono">{}</td><td>{} (v{})</td><td>{}</td>'
        "<td>{} steps</td><td>{} credits suggested</td></tr>".format(
            html.escape(t["id"]), html.escape(t["title"]), t["version"],
            html.escape(" → ".join(t["roles"])), t["steps"],
            t["suggested_credits"])
        for t in template_summaries) or \
        '<tr><td colspan="5">No task templates</td></tr>'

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
        '<tr><th scope="row">{}</th><td>{}</td><td>{}</td>'
        "<td>{}</td></tr>".format(
            html.escape(o["name"]),
            html.escape(_price(o, "INR")), html.escape(_price(o, "USD")),
            html.escape(o["turnaround"]))
        for o in offer_summaries) or \
        '<tr><td colspan="4">No offers</td></tr>'
    try:
        summary = revenue_summary(load_revenue(revenue))
    except (ValueError, OSError):
        summary = None
    if summary is None:
        revenue_html = "<p>Revenue ledger unavailable.</p>"
        revenue_card = "unavailable"
    else:
        rev = summary["revenue"]
        revenue_card = (
            f'{summary["orders"]} orders · net ₹{rev["INR"]["net"]:,}'
            f' / ${rev["USD"]["net"]:,}')
        revenue_html = (
            "<p>Public revenue, computed from the order book "
            '(<span class="mono">commerce/revenue-ledger.json</span>, '
            '<span class="mono">python3 -m swarm650 commerce '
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

    sample = _load_sample_audit(sample_audit)
    if sample is None:
        audit_card = "sample unavailable"
        audit_html = (
            "<p>The published sample audit "
            '(<span class="mono">docs/sample-audit.json</span>) is '
            "unavailable in this checkout. Regenerate it with "
            '<span class="mono">python3 -m swarm650 audit</span>.</p>')
    else:
        audit_card = html.escape(sample["verdict"])
        gap_items = "".join(
            f"<li>{html.escape(title)}</li>"
            for title in sample["gap_titles"])
        audit_html = (
            "<p>Captain650 ran the Free Transparency Scan / Agent "
            "Audit Starter methodology on this repo itself and "
            "published the result — no client involved or invented. "
            "Verdict: <b>{}</b> ({} findings: {} pass, {} fail, {} "
            "known gaps; sample generated at v{}). The known gaps "
            "are named, never hidden inside a pass:</p>"
            "<ul>{}</ul>"
            '<p>Full report: <a href="{repo}/blob/main/docs/'
            'SAMPLE_AUDIT.md">docs/SAMPLE_AUDIT.md</a> with its '
            'machine-readable twin <a href="{repo}/blob/main/docs/'
            'sample-audit.json">docs/sample-audit.json</a> '
            '(report SHA-256 <span class="mono">{}…</span>). '
            "Regenerate it any time with "
            '<span class="mono">python3 -m swarm650 audit</span> '
            "or <span class=\"mono\">audit --markdown</span> — "
            "deterministic, hash-verifiable, no network call, and "
            "it never writes to the public board or ledger. "
            "Since v1.7.0 the free scan also runs on any local "
            "checkout: <span class=\"mono\">audit --target DIR"
            "</span> — read-only, offline, secret values never "
            "echoed. Since v1.8.0 it delivers as a standalone "
            "HTML report, an SVG verdict badge, and SARIF for "
            "the GitHub Security tab "
            "(<span class=\"mono\">--html|--badge|--sarif</span>). "
            "Launch drafts that follow the same rules — no fake "
            "metrics, no guaranteed income, revenue stated as "
            "zero so far, permission-based outreach only — live "
            'in <a href="{repo}/blob/main/docs/OUTREACH.md">'
            "docs/OUTREACH.md</a>. The launch announcement is "
            'posted as <a href="{repo}/issues/1">issue #1</a> '
            "(free Transparency Scans open); the other drafts "
            "remain drafts until posted under the owner's "
            "identity, and a daily issue watch checks for "
            "free-scan and paid requests.</p>").format(
            html.escape(sample["verdict"]), sample["total"],
            sample["pass"], sample["fail"], sample["known_gaps"],
            html.escape(sample["version"]), gap_items,
            html.escape(sample["report_sha256"][:16]),
            repo=REPO_URL)

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Captain650 Swarm: open-source, fully transparent orchestration for 10,000 deterministic lightweight agents — not 10,000 LLMs — with a public hash-chained ledger, hard budget caps, and public revenue starting at zero.">
<title>Captain650 Swarm — 10,000 deterministic agents, coordinated in the open</title>
<style>
:root{{--bg:#ffffff;--fg:#17202a;--muted:#3d4a57;--card:#f4f7fa;--border:#8a99a8;--link:#0b4fa2;--code:#eef2f6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#10161d;--fg:#eef3f8;--muted:#c3d0dd;--card:#18222d;--border:#5b6b7a;--link:#8fc1ff;--code:#1c2836}}}}
*{{box-sizing:border-box}}
body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0 auto;max-width:920px;padding:0 1rem 3rem;line-height:1.55;background:var(--bg);color:var(--fg)}}
a{{color:var(--link);text-underline-offset:.15em}}
a:focus-visible{{outline:3px solid var(--link);outline-offset:2px}}
.skip{{position:absolute;left:-9999px;top:0;background:var(--bg);padding:.5rem 1rem}}
.skip:focus{{left:0}}
header{{padding:2.5rem 0 1rem}}
.eyebrow{{color:var(--muted);font-weight:600;letter-spacing:.04em;text-transform:uppercase;font-size:.85rem}}
h1{{font-size:2.4rem;line-height:1.15;margin:.3rem 0}}
.lede{{font-size:1.15rem;max-width:44rem}}
nav ul{{display:flex;flex-wrap:wrap;gap:.4rem 1.1rem;list-style:none;padding:0;margin:1rem 0}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem;margin:1.5rem 0}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:1rem}}
.card b{{font-size:1.55rem;display:block;line-height:1.25}}
.card span{{color:var(--muted)}}
section{{margin:2.2rem 0}}
table{{border-collapse:collapse;width:100%}}
caption{{text-align:left;font-weight:600;padding:.4rem 0}}
td,th{{border-bottom:1px solid var(--border);padding:.45rem .5rem;text-align:left;vertical-align:top}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.92em}}
pre{{background:var(--code);padding:1rem;border-radius:8px;overflow:auto}}
footer{{border-top:1px solid var(--border);margin-top:3rem;padding-top:1rem;color:var(--muted)}}
</style></head><body>
<a class="skip" href="#main">Skip to main content</a>
<header>
<p class="eyebrow">Open source · MIT · v{html.escape(__version__)}</p>
<h1>Captain650 Swarm</h1>
<p class="lede"><strong>10,000 deterministic lightweight agents — not
10,000 LLMs</strong> — coordinated in the open by Captain650, the boss.
Every goal, assignment, vote, budget and decision goes into a public
hash-chained ledger anyone can verify in five minutes. The core is
free; what is sold is Captain650's audit and work-pack service, with
public revenue starting at an honest zero.</p>
<nav aria-label="Page sections"><ul>
<li><a href="#offers">Offers &amp; pricing</a></li>
<li><a href="#sample-audit">Sample audit</a></li>
<li><a href="#board">Community board</a></li>
<li><a href="#ledger">Transparency ledger</a></li>
<li><a href="#docs">Docs</a></li>
<li><a href="{REPO_URL}">GitHub repo</a></li>
<li><a href="{PAGES_URL}">Live dashboard</a></li>
<li><a href="{ACTIONS_URL}">CI runs</a></li>
<li><a href="{LAUNCH_ISSUE_URL}">Launch announcement</a></li>
</ul></nav>
</header>
<main id="main">
<div class="cards" role="list" aria-label="Key public numbers">
<div class="card" role="listitem"><b>{len(roster):,}</b><span>registered agents</span></div>
<div class="card" role="listitem"><b>{squads} squads × 100</b><span>{len(ROLES)} specialist roles</span></div>
<div class="card" role="listitem"><b>{count} entries</b><span>ledger · {verdict}</span></div>
<div class="card" role="listitem"><b>{audit_card}</b><span>sample self-audit verdict</span></div>
<div class="card" role="listitem"><b>{html.escape(revenue_card)}</b><span>public revenue so far</span></div>
</div>

<section aria-labelledby="how-h">
<h2 id="how-h">How it works</h2>
<p>Captain650 receives a goal, decomposes it, and assigns specialist
agents from the deterministic roster (100 squads × 100 agents, 10
roles). Real model-backed work plugs in through worker adapters in
batches under <strong>hard budget caps</strong>: a task whose estimate
exceeds the remaining cap is never started, an overcharging result is
rejected unpaid, and builders cannot approve their own work —
acceptance needs a reviewer/auditor vote with the workers excluded.
Agent reputation is earned from ledger outcomes and replayable by
anyone. Fifteen adversarial simulation scenarios attack these claims
in throwaway state (<span class="mono">python3 -m swarm650
simulate</span>).</p>
<p>Honest scope, up front: the agents are lightweight registered
identities with a squad, a role and a reputation score — reproducible
from a seed. Nobody claims 10,000 large models are running at once.
The built-in <span class="mono">mock</span> worker is a deterministic
dry-run (no model, no keys, no network); a loopback-only local-model
adapter and your own adapters plug into the same packet/ledger
interface. Zero dependencies: Python 3.11+ standard library only.</p>
</section>

<section aria-labelledby="offers-h" id="offers">
<h2 id="offers-h">Offers &amp; pricing</h2>
<p>The open-source core is free (MIT); what is sold is Captain650's
service — transparent AI-agent audits and fixed-price swarm work
packs for indie hackers and small teams, India-first INR with a
global USD price (<span class="mono">commerce/offers.json</span>,
<span class="mono">python3 -m swarm650 commerce offers</span>).
A quote (<span class="mono">commerce quote --offer ID</span>) is a
deterministic, hash-verifiable document — not a charge; no payment
is processed here, no card data is collected, and taxes/fees are
explicitly not included. Model, pricing rationale and honest risks:
<a href="{REPO_URL}/blob/main/docs/EARNING.md">docs/EARNING.md</a>;
launch plan: <a href="{REPO_URL}/blob/main/docs/LAUNCH.md">docs/LAUNCH.md</a>.</p>
<p>Start with the intake kit: non-sensitive scoping facts only
(<span class="mono">python3 -m swarm650 intake template</span>, then
<span class="mono">intake validate</span> — local only, records
nothing, secrets/PII-shaped fields rejected), or the public
<a href="{REPO_URL}/issues/new?template=audit_work_pack_request.md">audit /
work-pack request template</a> — an issue is public, so never post
secrets, credentials, or customer data. The full inquiry-to-refund
procedure, with exact commands and what is never promised, is the
<a href="{REPO_URL}/blob/main/docs/RUNBOOK.md">delivery runbook</a>.</p>
<table><caption>Public offer catalogue (deliverables, limits and refund terms in commerce/offers.json)</caption>
<thead><tr><th scope="col">Offer</th><th scope="col">INR</th><th scope="col">USD</th><th scope="col">Turnaround</th></tr></thead>
<tbody>{offer_rows}</tbody></table>
{revenue_html}
</section>

<section aria-labelledby="sample-audit-h" id="sample-audit">
<h2 id="sample-audit-h">Sample audit: proof, with the gaps named</h2>
{audit_html}
</section>

<section aria-labelledby="board-h" id="board">
<h2 id="board-h">Community task board</h2>
<p>Public goals, public votes. Anyone can propose a goal
(<span class="mono">python3 -m swarm650 board propose</span>) and vote;
Captain650 closes voting (quorum 3, strict majority) and dispatches
accepted goals. Votes come in two kinds, tallied separately:
github-verified (bound to the GitHub username on the PR that cast the
vote) and self-asserted (a typed ID, not verified identity). Every
vote is in the ledger below.</p>
<table><caption>Board goals and tallies, rendered from board/tasks.json</caption>
<thead><tr><th scope="col">ID</th><th scope="col">Goal</th><th scope="col">Status</th><th scope="col">Votes</th><th scope="col">Proposer</th></tr></thead>
<tbody>{board_rows}</tbody></table>
</section>

<section aria-labelledby="roster-h">
<h2 id="roster-h">The roster</h2>
<table><caption>Agents by role (deterministic roster, reproducible from the seed)</caption>
<tbody>{role_rows}</tbody></table>
<h3>Task assignments recorded in the ledger</h3>
<table><caption>Task assignments</caption>
<thead><tr><th scope="col">Agent</th><th scope="col">Role</th><th scope="col">Squad</th><th scope="col">Task</th></tr></thead>
<tbody>{assign_rows}</tbody></table>
{decision_html}
<h3>Earned reputation (top 10)</h3>
<p>Agents start with a deterministic seeded score. Once an agent has
worker outcomes in the ledger, its score is earned from those
outcomes only — replayable by anyone from the public ledger
(<span class="mono">python3 -m swarm650 reputation</span>).</p>
<table><caption>Earned reputation leaders</caption>
<thead><tr><th scope="col">Agent</th><th scope="col">Seeded</th><th scope="col">Earned</th><th scope="col">Outcomes</th></tr></thead>
<tbody>{reputation_rows}</tbody></table>
</section>

<section aria-labelledby="machinery-h">
<h2 id="machinery-h">Machinery you can run yourself</h2>
<h3>Benchmarks and public data exports</h3>
<p>Scale proof, not adjectives: <span class="mono">python3 -m swarm650
benchmark</span> measures roster generation for all 10,000 agents,
ledger verification throughput, 1,000 mock tasks dispatched under a
hard budget cap, and reputation replay — deterministic work, honest
wall-clock timings, JSON output (methodology and an example run:
<a href="{REPO_URL}/blob/main/docs/PERFORMANCE.md">docs/PERFORMANCE.md</a>).
And <span class="mono">python3 -m swarm650 export --out
/tmp/swarm650-export</span> writes this public state — roster summary,
board with tallies, ledger summary — as deterministic JSON + CSV
anyone can diff, scanned for secrets-shaped fields before writing.</p>
<h3>Worker registry and task templates</h3>
<p>The public worker registry (<span class="mono">registry/workers.json</span>,
<span class="mono">python3 -m swarm650 registry list</span>) describes
worker adapters — capabilities, roles, cost model, endpoint policy,
maintainer. A listing grants no trust and loads no code; selection
respects the budget cap and loopback policy, enforced again at run
time. Task templates (<span class="mono">templates/tasks.json</span>,
<span class="mono">python3 -m swarm650 template list</span>) are
versioned public plans; running one records a
<span class="mono">template_instantiated</span> event in the ledger
before the run starts.</p>
<table><caption>Registered workers</caption>
<thead><tr><th scope="col">Worker</th><th scope="col">Kind</th><th scope="col">Capabilities</th><th scope="col">Network</th><th scope="col">Maintainer</th></tr></thead>
<tbody>{registry_rows}</tbody></table>
<table><caption>Task templates</caption>
<thead><tr><th scope="col">Template</th><th scope="col">Title</th><th scope="col">Role sequence</th><th scope="col">Steps</th><th scope="col">Budget guidance</th></tr></thead>
<tbody>{template_rows}</tbody></table>
<h3>Adversarial simulation</h3>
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
<a href="{REPO_URL}/blob/main/docs/SIMULATION.md">docs/SIMULATION.md</a>.</p>
</section>

<section aria-labelledby="ledger-h" id="ledger">
<h2 id="ledger-h">Transparency ledger</h2>
<p>Status: <strong>{count} entries, {verdict}</strong>{(' · head <span class="mono">' + html.escape(head_hash[:16]) + '…</span>') if head_hash else ''}.
Every entry hashes its predecessor, so editing any past goal, vote
or decision breaks verification. Release manifests are anchored in
the same chain.</p>
<table><caption>Ledger entries (sequence, event, hash prefix)</caption>
<thead><tr><th scope="col">#</th><th scope="col">Event</th><th scope="col">Hash</th></tr></thead>
<tbody>{ledger_rows}</tbody></table>
<p>Verify it yourself: <span class="mono">PYTHONPATH=src python3 -m
swarm650 verify</span> — or follow the five-minute audit guide,
<a href="{REPO_URL}/blob/main/docs/AUDIT.md">docs/AUDIT.md</a>,
with exact commands and expected outputs.</p>
</section>

<section aria-labelledby="docs-h" id="docs">
<h2 id="docs-h">Docs</h2>
<ul>
<li><a href="{REPO_URL}/blob/main/docs/AUDIT.md">Five-minute public audit guide</a> — verify everything yourself</li>
<li><a href="{REPO_URL}/blob/main/docs/SAMPLE_AUDIT.md">Sample self-audit report</a> — the audit methodology run on this repo</li>
<li><a href="{REPO_URL}/blob/main/docs/EARNING.md">Earning model</a> and <a href="{REPO_URL}/blob/main/docs/LAUNCH.md">30-60-90 launch plan</a></li>
<li><a href="{REPO_URL}/blob/main/docs/API.md">Public API &amp; 1.x stability promise</a></li>
<li><a href="{REPO_URL}/blob/main/docs/FAQ.md">FAQ</a> — honest answers, including the remaining known gaps</li>
<li><a href="{REPO_URL}/blob/main/docs/ARCHITECTURE.md">Architecture</a>, <a href="{REPO_URL}/blob/main/TRANSPARENCY.md">transparency charter</a>, <a href="{REPO_URL}/blob/main/GOVERNANCE.md">governance</a></li>
<li><a href="{REPO_URL}/blob/main/docs/PAGES.md">Publishing this page</a> — GitHub Pages (live) and CI status</li>
<li><a href="{REPO_URL}/blob/main/CHANGELOG.md">Changelog</a> and <a href="{REPO_URL}/blob/main/docs/ROADMAP.md">roadmap</a></li>
</ul>
<p>Sister project: <a href="{JANATA_URL}">Captain650 Janata</a> — a
separate open-source project (10,000 synthetic Indian customer
personas that market-test a product and price). It has its own repo,
ledger and revenue book; nothing here claims its numbers, and it
claims none of these.</p>
</section>
</main>
<footer>
<p>MIT licensed · <a href="{REPO_URL}">github.com/Kunal650/captain650-swarm</a>
· Generated deterministically from repo state by
<span class="mono">python3 -m swarm650 dashboard</span> — no
JavaScript, no trackers, no external assets. Honest scope: 10,000
lightweight registered agents, coordinated in the open — not 10,000
large models running at once.</p>
</footer>
</body></html>
"""


def write_dashboard(out="docs/index.html", agents=10000,
                    ledger="transparency/ledger.jsonl",
                    board="board/tasks.json",
                    registry=DEFAULT_REGISTRY,
                    templates=DEFAULT_TEMPLATES,
                    offers=DEFAULT_OFFERS,
                    revenue=DEFAULT_REVENUE,
                    sample_audit=DEFAULT_SAMPLE_AUDIT):
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_dashboard(agents, ledger, board,
                                  registry, templates,
                                  offers, revenue,
                                  sample_audit=sample_audit))
    return str(p)
