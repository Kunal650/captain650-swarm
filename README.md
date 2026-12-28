# Captain650 Swarm

**An open-source, fully transparent operating system for 10,000 AI agents.**

Captain650 is the boss/orchestrator. It receives a goal, breaks it into tasks,
assigns specialist agents, records every decision in a public hash-chained
ledger, and lets anyone audit what happened and why.

> Honest scope: this repository can *register, coordinate and simulate*
> 10,000 lightweight agents. It does not pretend that 10,000 large language
> models are running at the same time. Real model-backed workers can plug in
> through the same task/ledger interface, in batches, with budget and safety caps.

## Why

Most multi-agent demos are black boxes. Captain650 Swarm is the opposite:

- **Open source** — MIT licensed, no hidden core.
- **Full transparency** — goals, assignments, votes and results go into an
  append-only, hash-chained public ledger (`transparency/ledger.jsonl`).
- **One accountable boss** — Captain650 assigns work and owns the final call;
  agents propose, review and vote, they do not silently act.
- **Reproducible** — the 10,000-agent roster is generated deterministically
  from a seed. Anyone can regenerate and verify it.
- **Zero dependencies** — Python 3.11+ standard library only.

## Quick start

```bash
PYTHONPATH=src python3 -m swarm650 demo --agents 10000 --goal "Design a public AI research lab"
PYTHONPATH=src python3 -m swarm650 work --goal "Design a public AI research lab" --budget 100
PYTHONPATH=src python3 -m swarm650 board list
PYTHONPATH=src python3 -m swarm650 reputation
PYTHONPATH=src python3 -m swarm650 benchmark
PYTHONPATH=src python3 -m swarm650 simulate
PYTHONPATH=src python3 -m swarm650 export --out /tmp/swarm650-export
PYTHONPATH=src python3 -m swarm650 commerce offers
PYTHONPATH=src python3 -m swarm650 commerce quote --offer agent-audit-starter --currency INR
PYTHONPATH=src python3 -m swarm650 commerce revenue
PYTHONPATH=src python3 -m swarm650 intake template
PYTHONPATH=src python3 -m swarm650 intake validate --record intake.json
PYTHONPATH=src python3 -m swarm650 audit
PYTHONPATH=src python3 -m swarm650 audit --markdown
PYTHONPATH=src python3 -m swarm650 audit --target /path/to/your-agent-repo
PYTHONPATH=src python3 -m swarm650 audit --target /path/to/your-agent-repo --html > scan.html
PYTHONPATH=src python3 -m swarm650 audit --target /path/to/your-agent-repo --badge > scan-badge.svg
PYTHONPATH=src python3 -m swarm650 audit --target /path/to/your-agent-repo --sarif > scan.sarif
PYTHONPATH=src python3 -m swarm650 dashboard
PYTHONPATH=src python3 -m swarm650 registry list
PYTHONPATH=src python3 -m swarm650 registry select --role researcher --budget 100
PYTHONPATH=src python3 -m swarm650 template list
PYTHONPATH=src python3 -m swarm650 template run --id research-brief --goal "Your question"
PYTHONPATH=src python3 -m swarm650 board propose --title "Your goal" --proposer your-name
PYTHONPATH=src python3 -m swarm650 board vote --id G-xxxxxxxxxx --voter your-name --choice approve
PYTHONPATH=src python3 -m swarm650 verify --ledger transparency/ledger.jsonl
PYTHONPATH=src python3 -m swarm650 release --verify
PYTHONPATH=src python3 examples/end_to_end.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Architecture

```
                 ┌────────────────────┐
   Goal ───────► │  Captain650 (boss) │
                 └─────────┬──────────┘
                           │ decomposes + assigns
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
   100 squads        10 roles each      reviewers/auditors
   × 100 agents      (research, build,  (vote, veto unsafe
   = 10,000 agents    test, document…)   or unverified work)
        └──────────────────┼──────────────────┘
                           ▼
              Public transparency ledger
              (hash-chained, append-only)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
[docs/AUDIT.md](docs/AUDIT.md) (verify everything yourself in five
minutes), [docs/API.md](docs/API.md) (the public API and stability
promise), [docs/FAQ.md](docs/FAQ.md) (honest answers, including
what is *not* live yet), [docs/END_TO_END.md](docs/END_TO_END.md)
(the whole flow in one runnable example),
[docs/PERFORMANCE.md](docs/PERFORMANCE.md) (scale proof),
[docs/SIMULATION.md](docs/SIMULATION.md) (attack the safety claims
yourself), [docs/EARNING.md](docs/EARNING.md) (how this earns:
free core, paid audits/work packs, public revenue from zero),
[docs/LAUNCH.md](docs/LAUNCH.md) (30-60-90 day launch plan),
[docs/SAMPLE_AUDIT.md](docs/SAMPLE_AUDIT.md) (the audit
methodology run on this repo itself, known gaps included),
[docs/OUTREACH.md](docs/OUTREACH.md) (honest launch drafts; the
launch announcement is posted as issue #1, the rest remain drafts),
[docs/PAGES.md](docs/PAGES.md) (GitHub Pages live at
kunal650.github.io/captain650-swarm and CI status),
[docs/RUNBOOK.md](docs/RUNBOOK.md) (client intake + delivery
runbook: inquiry to refund, exact commands),
[TRANSPARENCY.md](TRANSPARENCY.md) and
[docs/ROADMAP.md](docs/ROADMAP.md).

## Status

v1.8.0 — deterministic roster, orchestrator, ledger, CLI, tests, a public
landing page + dashboard (`docs/index.html`, regenerate with
`python3 -m swarm650 dashboard`; live on GitHub Pages at
[kunal650.github.io/captain650-swarm](https://kunal650.github.io/captain650-swarm/),
see [docs/PAGES.md](docs/PAGES.md)),
model-backed worker adapters with hard budget caps (including a
local-model example), signed releases with reproducible builds, a
community task board with public goals and public votes
(`board/tasks.json`) — self-asserted and GitHub-verified, tallied
separately — earned agent reputation replayed from the ledger, a
five-minute public audit guide ([docs/AUDIT.md](docs/AUDIT.md)),
community governance ([GOVERNANCE.md](GOVERNANCE.md),
[SECURITY.md](SECURITY.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)),
benchmarks at advertised scale, deterministic public data exports
(JSON + CSV), a public worker plugin registry
(`registry/workers.json`), a versioned task template library
(`templates/tasks.json`), board dispatch through a template and a
registry-selected worker, a runnable end-to-end example
(`examples/end_to_end.py`), and a documented public API with a
1.x stability promise ([docs/API.md](docs/API.md)), and an
adversarial simulation suite (`python3 -m swarm650 simulate`,
[docs/SIMULATION.md](docs/SIMULATION.md)) that attacks the budget
caps, vote rules, registry and ledger in throwaway state, and an
earning engine (`python3 -m swarm650 commerce …`,
[docs/EARNING.md](docs/EARNING.md)): a validated public offer
catalogue (free scan, fixed-price audits and swarm work packs,
India-first INR + global USD), deterministic hash-verifiable
quotes, a privacy-safe order book (customers only as a salted
hash), and a public revenue ledger starting at zero — no fake
sales, and a sample self-audit
(`python3 -m swarm650 audit`, [docs/SAMPLE_AUDIT.md](docs/SAMPLE_AUDIT.md)
+ `docs/sample-audit.json`) that runs the audit methodology on
this repo itself — verdict pass-with-known-gaps, no invented
client — plus an outreach kit of honest launch drafts
([docs/OUTREACH.md](docs/OUTREACH.md); the launch announcement is
posted as [issue #1](https://github.com/Kunal650/captain650-swarm/issues/1),
free Transparency Scans open, the other drafts remain drafts),
and a landing-page polish of `docs/index.html`
(honest hero, offers/pricing, sample-audit verdict, revenue at
zero, board goals, ledger status; accessible, no JavaScript, no
external assets — only github.com/Kunal650 links plus the page's
own kunal650.github.io address), and a client
intake kit + delivery runbook (`python3 -m swarm650 intake
template|validate`, [docs/RUNBOOK.md](docs/RUNBOOK.md)): an audit /
work-pack issue template that asks only non-sensitive scoping
facts (an issue is public — never secrets or customer data), a
local intake validator that rejects secrets/PII-shaped fields and
produces a deterministic scoping summary with a suggested offer
and quote inputs (records nothing, no network call), and the
full inquiry → free scan → quote → payment verification →
delivery → revenue → refund procedure with exact commands, time
budgets, and what is never promised, and a target audit
(`python3 -m swarm650 audit --target DIR`, v1.7) that makes the
free Transparency Scan real for client repos: a read-only,
offline, deterministic pattern scan of any local agent-project
directory (docs/CI/tests presence, secret-shaped strings
reported by location only — values never echoed, committed
`.env`, transparency log, dependency manifest, TODO density,
large binaries, prompt/tool/budget/human-approval
observations; no target code executed, symlinks never
followed), and client-deliverable renderings of any audit report
(v1.8): `--html` (standalone accessible HTML, inline CSS, no
JavaScript or external assets, every target-derived string
escaped), `--badge` (shields-style SVG stating the verdict and
counts only — never "certified" or "secure"), and `--sarif`
(SARIF 2.1.0 for the GitHub Security tab, non-pass findings as
results with `file:line` locations where observed). Badge
snippet for a scanned repo's README:
`![transparency scan](scan-badge.svg)` after generating the SVG
with `audit --target . --badge > scan-badge.svg` — regenerate it
when the tree changes; it is a snapshot, not a live claim. CI is running on GitHub
(`.github/workflows/ci.yml` added via the web UI on 2026-12-27,
run #1 started; live runs at
[github.com/Kunal650/captain650-swarm/actions](https://github.com/Kunal650/captain650-swarm/actions))
and the dashboard is live on GitHub Pages; a daily issue watch
checks for free-scan and paid requests. See
[CHANGELOG.md](CHANGELOG.md).

## Workers and budget caps (v0.3)

`python3 -m swarm650 work --goal "..." --budget 100` runs a goal through
worker adapters. Each worker receives a task packet (goal, role, constraints,
budget, deadline) and returns a result packet (output, evidence, cost); both
packets are hashed into the transparency ledger. The budget and worker are
logged before the run starts, every task's estimated cost is checked against
the remaining cap *before* it runs, and a run that would exceed its budget
stops and logs a `budget_exceeded` event instead of spending. Acceptance
still needs a reviewer/auditor vote, with the workers excluded — builders
cannot approve their own work.

The built-in `mock` worker is a deterministic dry-run: no model, no API keys,
no network, so demos and tests run anywhere. Real providers plug in as
adapters (`CallableWorkerAdapter` in `src/swarm650/workers.py`, see
`examples/worker_demo.py`); they are never required, and a worker only ever
receives its task packet — credentials stay inside the operator's adapter
and never enter a packet or the ledger.

## Signed releases and reproducible builds (v0.4)

`python3 -m swarm650 release` writes `transparency/release-manifest.json`:
canonical JSON listing the SHA-256 of every shipped file, the version, the
ledger head hash and entry count, and the test count — recomputable
byte-for-byte by anyone, and identical if generated twice. The manifest's
own SHA-256 is anchored in the hash-chained transparency ledger as a
`release` event. `python3 -m swarm650 release --verify` fails loudly if any
shipped file changed, went missing, or was added after the release.

Honest scope: this "signature" is tamper evidence, not a cryptographic
identity claim — there is no private key yet. A real signing key would sign
that same manifest hash later, without changing the format; the details and
the plug-in point are documented in `src/swarm650/release.py`.

## Community task board (v0.5)

Public goals, public votes — no server. The board is a file in this repo,
[`board/tasks.json`](board/tasks.json), changed through the CLI and reviewed
like any other change:

```bash
python3 -m swarm650 board propose --title "Your goal" --proposer your-name
python3 -m swarm650 board vote --id G-xxxxxxxxxx --voter your-name --choice approve
python3 -m swarm650 board list
python3 -m swarm650 board close --id G-xxxxxxxxxx      # Captain650 closes voting
python3 -m swarm650 board dispatch --id G-xxxxxxxxxx --budget 100
```

To propose or vote as an outsider: fork, run the command, open a pull
request with the changed `board/tasks.json` and `transparency/ledger.jsonl`.
Goal IDs are deterministic (hash of proposer + title). Lifecycle:
`proposed → voting → accepted/rejected → in_progress → done`. Quorum is 3
votes; accepted means approvals strictly exceed rejections at close (a tie
rejects). Every proposal, vote, transition and dispatch result is appended
to the transparency ledger, and the dashboard shows the board with tallies.
Accepted goals are dispatched by Captain650 through the budget-capped
worker run, and the result is linked back onto the board entry.

Honest scope: `board vote` IDs are **self-asserted strings** — the code
enforces one vote per ID per goal, but cannot prove two IDs are two
people. Since v0.7 there is also a **GitHub-verified** vote (next
section); the two kinds are always tallied separately. Tallies are a
public signal, not a verified election.

## Local-model worker (v0.6)

```bash
ollama serve && ollama pull llama3.1   # or any OpenAI-compatible local server
PYTHONPATH=src python3 -m swarm650 work --worker local --model llama3.1 \
    --endpoint http://localhost:11434/v1 \
    --goal "Design a public AI research lab" --budget 100
```

`LocalModelWorker` (`src/swarm650/workers.py`, example in
`examples/local_model_demo.py`) uses only the standard library. What
leaves your machine: only the task prompt (goal, role, task,
constraints), sent only to the endpoint *you* configure — loopback by
default, and a non-loopback endpoint is refused unless you explicitly
pass `--allow-remote`. No API key is needed locally; if you set one it
goes only to that endpoint as a header, never into a packet or the
ledger. If the server is down, the run stops with a `worker_error`
ledger event and spends nothing on that task. The deterministic `mock`
worker remains the default; tests mock the HTTP layer and never touch
the network.

## Earned reputation (v0.6)

Agents start with a deterministic seeded score. Once an agent has
worker outcomes in the public ledger, its score is earned from those
outcomes only — accepted results, completed-but-unaccepted results,
and results rejected for blowing the budget cap — by a documented
formula (`src/swarm650/reputation.py`). Anyone can replay the ledger
and recompute every score:

```bash
PYTHONPATH=src python3 -m swarm650 reputation
```

Captain650's picks and the reviewer/auditor approval threshold use
these effective scores. There is no hidden reputation database.

## Audit it yourself (v0.6)

[docs/AUDIT.md](docs/AUDIT.md) is a five-minute, copy-paste audit for
a stranger with a fresh clone: roster determinism, ledger chain,
release manifest, budget caps, board votes, and earned reputation —
exact commands, exact expected outputs.

## Verified votes, moderation, governance (v0.7)

A vote cast in a pull request can be bound to the GitHub account that
opened it. A maintainer fetches the PR record **from GitHub** (author
login, PR number, head SHA — never from text the voter supplies) and
imports it:

```bash
PYTHONPATH=src python3 -m swarm650 board import-vote --record pr-record.json
# {"author": "octocat", "pr_number": 12, "goal_id": "G-...",
#  "choice": "approve", "head_sha": "<40 hex>", "repo": "Kunal650/captain650-swarm"}
```

The vote is stored as `github-verified` with the PR number and head
SHA on the board and in the ledger, so anyone can re-open the PR and
check it. Honest scope: the tool trusts the record it is handed and
makes no network call — the maintainer fetch procedure in
[GOVERNANCE.md](GOVERNANCE.md) is the verification, and a forged
import is detectable from the stored PR reference. One person, one
vote across both kinds (a self-asserted `alice` blocks a verified
`Alice`), and one PR imports at most one vote.

Board moderation is enforced in code: title 3–120 characters,
description ≤ 2000, notes ≤ 1000, duplicate open goals rejected, at
most 5 open goals per proposer. [GOVERNANCE.md](GOVERNANCE.md) states
who decides what (Captain650 is boss; the board is a public signal,
never invisible action), [SECURITY.md](SECURITY.md) covers private
vulnerability reporting, and issue/PR templates live under `.github/`.

## Benchmarks and public data exports (v0.8)

Scale proof, not adjectives:

```bash
PYTHONPATH=src python3 -m swarm650 benchmark
PYTHONPATH=src python3 -m swarm650 simulate
PYTHONPATH=src python3 -m swarm650 export --out /tmp/swarm650-export
```

`benchmark` measures, as machine-readable JSON: roster generation
for all 10,000 agents, ledger verification throughput (public
ledger plus a synthetic 1,000-entry chain), 1,000 mock tasks
dispatched under a hard budget cap with every packet hashed into a
throwaway ledger, and reputation replay applied to the full
roster. The work is deterministic — counts, roster hash, and
credits spent match on every machine; the seconds are your wall
clock and will vary. Methodology and one dated example run:
[docs/PERFORMANCE.md](docs/PERFORMANCE.md).

`export` writes the public state — roster summary (squads, roles,
reputation leaders), board state with verified/self-asserted
tallies, ledger summary with head hash and per-event counts — as
`export.json` plus five CSV tables. Ordering is deterministic
(same state, identical bytes), and the export scans itself for
secrets-shaped field names and refuses to write if one appears.
Export outside the repo: generated exports are not shipped files.

## Worker registry and task templates (v0.9)

The worker plugin registry is a public catalogue, not a trust
decision. [`registry/workers.json`](registry/workers.json) describes
each adapter — name, kind, capabilities, roles served, cost model,
endpoint policy, maintainer — and anyone can propose a new entry by
pull request:

```bash
PYTHONPATH=src python3 -m swarm650 registry list
PYTHONPATH=src python3 -m swarm650 registry validate
PYTHONPATH=src python3 -m swarm650 registry select --role researcher --budget 100
PYTHONPATH=src python3 -m swarm650 registry select --capability model
PYTHONPATH=src python3 -m swarm650 work --goal "..." --budget 100 --registry-worker mock
```

Validation rejects secrets-shaped field names and secret-shaped
values anywhere in an entry — the registry must never carry a
credential. Selection is deterministic (no-network workers first,
then by name) and respects the existing hard rules: a worker whose
cheapest task exceeds the budget is not selected, a non-loopback
endpoint is refused without explicit `--allow-remote` opt-in, and
the orchestrator still checks every task's cost against the budget
cap before charging anything. Only the two built-in kinds
(`builtin-dry-run`, `local-model`) can be constructed from the
registry by this code; any other entry is a description an operator
reads before building the adapter in their own code. The registry
loads no code and grants no trust — the shipped entries describe
exactly the `mock` and `local-model` workers above, honestly.

Task templates are versioned public plans in
[`templates/tasks.json`](templates/tasks.json) — research brief,
code review, test plan, doc draft, audit checklist — each a role
sequence with budget guidance and acceptance criteria:

```bash
PYTHONPATH=src python3 -m swarm650 template list
PYTHONPATH=src python3 -m swarm650 template show --id research-brief
PYTHONPATH=src python3 -m swarm650 template instantiate --id research-brief --goal "Your question"
PYTHONPATH=src python3 -m swarm650 template run --id research-brief --goal "Your question"
```

Templates are data, validated like the registry (including the
secrets scan) and deterministic: the same template and goal always
instantiate the same plan, identified by the template's SHA-256.
`instantiate` only prints the plan and records nothing; `run`
executes it through Captain650 under the hard budget cap (default:
the template's suggested budget) and writes a
`template_instantiated` event — template ID, version and hash,
goal, budget, worker, acceptance criteria — to the ledger before
the run starts. Acceptance still needs every task completed within
budget plus the reviewer/auditor vote, workers excluded; the mock
worker does not evaluate the acceptance criteria, and no template
bypasses the cap, the vote, or Captain650.

## v1.0.0 — stability milestone

v1.0.0 freezes the public surface: every CLI command, flag,
default, exit code, and JSON format is documented in
[docs/API.md](docs/API.md) with a 1.x stability promise (additive
changes only; breaking changes require 2.0.0 and migration notes)
and a deprecation policy. [docs/FAQ.md](docs/FAQ.md) answers the
obvious questions honestly — no, these are not 10,000 LLMs (the
dashboard has since gone live on GitHub Pages and CI is running;
see [docs/PAGES.md](docs/PAGES.md)) — and
[docs/END_TO_END.md](docs/END_TO_END.md) walks
through `examples/end_to_end.py`: propose → vote → close →
dispatch → reputation → export in a throwaway directory, with
exact expected output.

Board dispatch now composes the pieces: an accepted goal can run
as a task template through a registry-selected worker, still
under the hard budget cap and the reviewer/auditor vote:

```bash
PYTHONPATH=src python3 -m swarm650 board dispatch --id G-xxxxxxxxxx \
    --template research-brief --registry-worker mock
```

Exit codes were made consistent for the freeze: `verify` on a
missing or malformed ledger reports `{"valid": false, ...}` and
exits 1 instead of crashing, validation errors exit 2 with
`{"error": ...}` on stderr, and `board dispatch` exits 2 when the
dispatched run was not accepted, exactly like `work` and
`template run`.

## Adversarial simulation (v1.1)

```bash
PYTHONPATH=src python3 -m swarm650 simulate
PYTHONPATH=src python3 -m swarm650 verify --expect-head <hash> --expect-entries <n>
```

Fifteen deterministic scenarios attack the safety claims — an
overcharging worker, a crashing worker, budget exhaustion, tied
and below-quorum votes, duplicate votes and PR imports, secrets
smuggled into the worker registry, and ledger editing, reordering,
truncation and full-history rewriting — each in throwaway state,
each reporting expected vs observed as JSON. The public board and
ledger are never touched, and the same seed produces byte-identical
output anywhere. Honest limit, stated in the output itself:
truncating the ledger tail or rewriting history with fresh hashes
leaves a chain that verifies — those are caught only against an
anchored head hash / entry count, which is what the new
`verify --expect-head/--expect-entries` flags compare against.
Methodology and an actual run: [docs/SIMULATION.md](docs/SIMULATION.md).

## Earning engine (v1.2)

The open-source core is free; what is sold is Captain650's
service — affordable transparent AI-agent audits and fixed-price
swarm work packs for indie hackers and small teams, India-first
INR with a global USD price:

```bash
PYTHONPATH=src python3 -m swarm650 commerce offers
PYTHONPATH=src python3 -m swarm650 commerce quote --offer agent-audit-starter --currency INR
PYTHONPATH=src python3 -m swarm650 commerce revenue
PYTHONPATH=src python3 -m swarm650 commerce orders list
```

Free Transparency Scan ₹0/$0 · Agent Audit Starter ₹4,999/$99
(48 hours) · Swarm Work Pack ₹9,999/$199 · Transparency Audit
Pro ₹49,999/$999 · Assurance Retainer ₹24,999/mo / $499/mo ·
GitHub Sponsors (sponsor-chosen; buys no service or influence).
The catalogue ([`commerce/offers.json`](commerce/offers.json)) is
validated public data — deliverables, limits, turnaround and
refund/cancellation terms in the file, secrets- and PII-shaped
fields rejected. A quote is a deterministic document whose
SHA-256 anyone can recompute; it is **not a charge** — no payment
is processed here, no card data is collected, and taxes/fees are
explicitly not included in the quoted total.

Revenue is public and starts at zero:
[`commerce/revenue-ledger.json`](commerce/revenue-ledger.json)
ships with zero orders and zero revenue — no fake sales,
customers, or testimonials. Orders move
`quoted → paid → delivered` (refunded/cancelled per the rules),
customers appear only as a salted hash (names/emails are rejected
by the tooling), a paid order must match the public catalogue
amount and a recomputable quote hash, and the maintainer records
payment only after verifying the receipt outside the repo — the
same honesty pattern as verified votes. Model, pricing rationale
and honest risks: [docs/EARNING.md](docs/EARNING.md); the
30-60-90 day no-spam launch plan: [docs/LAUNCH.md](docs/LAUNCH.md).

## Sample audit and outreach kit (v1.3)

Sellable proof, honestly labelled: Captain650 ran the Free
Transparency Scan / Agent Audit Starter methodology on this repo
itself and published the result.

```bash
PYTHONPATH=src python3 -m swarm650 audit            # JSON report
PYTHONPATH=src python3 -m swarm650 audit --markdown # Markdown rendering
```

The report ([docs/SAMPLE_AUDIT.md](docs/SAMPLE_AUDIT.md), twin
`docs/sample-audit.json`) checks roster determinism, the ledger
chain, the release manifest, hard budget caps (workers excluded
from the vote), board tallies against ledger vote events, the
adversarial simulation, registry/template validation, offer and
quote recomputation with public revenue, reputation replay, and
deterministic public exports — each finding with severity, the
evidence command, observed values, and a recommendation. The
verdict is **pass-with-known-gaps** (12 pass, 0 fail, 2 known
gaps since v1.6.0): CI is running on GitHub and the dashboard is
live on GitHub Pages — both pass findings, with live status
maintainer-reported because the audit makes no network call —
while the release anchor is still tamper evidence rather than an
identity signature, and the seeded board votes are self-asserted. No client is involved
or invented, revenue remains zero in the public order book, and
the report carries a SHA-256 over its canonical JSON that anyone
can recompute. The audit makes no network call and never writes
to the public board or ledger; budget, simulation and export
checks run in throwaway state. Exit `0` unless a finding fails
(`1`); known gaps do not fail the audit and are never hidden
inside a pass.

[docs/OUTREACH.md](docs/OUTREACH.md) is the matching launch kit:
GitHub/X/LinkedIn/Indie Hackers/Product Hunt drafts,
permission-based DM/email templates (value-first, one follow-up
maximum, never spam), a pricing one-pager, and objection answers
— no fake metrics, no guaranteed income, revenue stated as zero
so far. The launch announcement is posted as
[issue #1](https://github.com/Kunal650/captain650-swarm/issues/1);
the remaining drafts stay drafts until posted under Kunal's
identity ([docs/LAUNCH.md](docs/LAUNCH.md)).

## Landing page and dashboard (v1.4)

`docs/index.html` is now a proper landing page first and a
dashboard second, regenerated deterministically from repo state:

```bash
PYTHONPATH=src python3 -m swarm650 dashboard
```

The hero states the honest scope up front — 10,000 deterministic
lightweight agents, not 10,000 LLMs — followed by the key public
numbers, offers and pricing, the sample-audit verdict with its
known gaps named, public revenue (zero, rendered as zero), the
community board goals with tallies, the roster and earned
reputation, the worker registry and task templates, and the full
transparency ledger with its verification status. Offers, revenue,
verdict, tallies and ledger status are rendered from the same
public files the CLI reads, so the page cannot claim numbers the
repo does not back up. It is semantic, accessible HTML (skip link,
labelled sections, table captions, visible focus, light/dark
contrast) with **no JavaScript and no external assets, fonts or
trackers** — the only absolute URLs are `github.com/Kunal650`
links plus the page's own `kunal650.github.io/captain650-swarm`
address, enforced by tests (`tests/test_dashboard.py`).

The page is **live on GitHub Pages** at
[kunal650.github.io/captain650-swarm](https://kunal650.github.io/captain650-swarm/)
(branch `main`, folder `/docs`, enabled 2026-12-27), and **CI is
running on GitHub** (workflow added via the web UI the same day;
[Actions](https://github.com/Kunal650/captain650-swarm/actions)).
[docs/PAGES.md](docs/PAGES.md) records how both were enabled and
the honest limits of the offline claims.

## Client intake and delivery runbook (v1.5)

The front door for the earning engine, privacy-safe by construction:

```bash
PYTHONPATH=src python3 -m swarm650 intake template > intake.json
# edit intake.json: scoping facts only
PYTHONPATH=src python3 -m swarm650 intake validate --record intake.json
```

An intake is a small JSON document of scoping facts — requested
offer (or `not-sure`), intent, currency, workflow count, team-size
band, stack, material that could be shared, records and budget
controls today, timeline, a short goal summary. There is no field
for a name, email, or credential, and validation rejects
secrets-shaped and PII-shaped fields and values (including
phone/card-shaped digit sequences in free text). Validation is
local and read-only: no network call, nothing recorded, nothing
leaves the machine. The deterministic summary states a suggested
offer with reasons, readiness warnings, and the exact quote inputs
for `commerce quote` — a suggestion is not a quote, not a charge,
and not a promise of availability.

Prefer to start in public? The *Audit / work-pack request* issue
template mirrors the same fields and opens with the warning that
matters: an issue is public, so share scoping facts only — never
secrets, credentials, customer data, or contact/payment details.
Material for an audit is agreed in writing first and shared only
through a channel the maintainer confirms.

[docs/RUNBOOK.md](docs/RUNBOOK.md) is the whole delivery
procedure: inquiry → free scan → quote → payment verification
(external, maintainer, from the provider/bank record — never a
customer screenshot) → order record → delivery → public revenue
→ refund path, with exact commands, per-offer time budgets, a
quality checklist, and what is never promised (no guaranteed
outcomes, no security certification, no credential access, no
private side deals, no fake anything).

## Sister project: Captain650 Janata

[Captain650 Janata](https://github.com/Kunal650/captain650-janata)
is a separate open-source project under the same boss: 10,000
synthetic Indian customer personas that market-test a founder's
product and price before they spend on stock, ads or surveys. It
has its own repository, transparency ledger and public revenue
book. The two projects cross-link, but neither claims the other's
numbers, revenue or results.
