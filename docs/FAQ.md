# Frequently asked questions

Short answers, honest scope. Where an answer has a longer version,
it links to it. If any claim here is stronger than the code, that
is a bug — propose it on the board.

## Are these 10,000 LLMs?

No. The 10,000 agents are lightweight registered agents —
deterministic identities with a squad, a role, and a reputation
score, generated from a seed anyone can reproduce
(`python3 -m swarm650 agents`). Captain650 coordinates them:
assigns tasks, runs reviewer/auditor votes, tracks earned
reputation, and records everything in the public ledger. Real
model-backed work plugs in through worker adapters, in batches,
under hard budget caps — the built-in `mock` worker (no model at
all), a local-model adapter for a model on your own machine, or
your own adapter code. Nobody here claims 10,000 large models are
running at once; the README says so in its second paragraph.

## Who is in charge?

Captain650 is the boss/orchestrator: it decomposes goals, assigns
agents, closes board voting, dispatches accepted goals, and owns
the accept/reject call (backed by a reviewer/auditor vote with
workers excluded). The repository owner, Kunal (GitHub
`Kunal650`), owns the repository itself. Agents and community
members propose, build, review, and vote — they do not silently
act. See [GOVERNANCE.md](../GOVERNANCE.md).

## What does the transparency ledger prove?

That the public record is internally consistent and
tamper-evident: every goal, assignment, vote, budget, packet hash,
and decision is appended to a hash-chained log
(`transparency/ledger.jsonl`), so editing history breaks
`python3 -m swarm650 verify`. Release manifests are anchored in
the same chain, board tallies can be cross-checked against ledger
events, and reputation replays from history. The five-minute
version is [docs/AUDIT.md](AUDIT.md) — run it yourself.

## What does it not prove?

- That the agents are large models (they are not; see above).
- That a self-asserted voter ID is a particular person (it is a
  typed string; github-verified votes are stronger — see below).
- Who produced a release: the manifest anchor is tamper evidence,
  not an identity signature. There is no signing key yet, and the
  docs say so wherever the word "signed" appears.
- That work done outside this repo (e.g. inside an operator's own
  model adapter) happened as described — the ledger records the
  task packet, result packet, and cost that came back, hashed.

## What does it cost to run?

The core costs nothing: Python 3.11+ standard library, zero
dependencies, no API keys, and the default `mock` worker makes no
network calls. "Credits" in budget caps are a local accounting
unit, not money — nothing here charges or pays anyone. If you run
the local-model worker, the cost is your own hardware and
electricity. If you write an adapter for a paid provider, you pay
that provider under your own account, and the credit cap still
bounds how much work a run will request.

## What about privacy? What leaves my machine?

By default, nothing: no network calls, no telemetry, no keys.
Two deliberate exceptions, both operator-controlled:

- The **local-model worker** sends only the task prompt (goal,
  role, task, constraints) to the endpoint *you* configure —
  loopback by default; a non-loopback endpoint is refused unless
  you pass `--allow-remote`. An optional API key goes only to that
  endpoint as a header, never into a packet or the ledger.
- **Publishing**: the board and ledger are public by design. Never
  put secrets, credentials, or private data in a goal, vote, note,
  registry entry, or template — validation rejects secrets-shaped
  fields/values in the registry and templates, exports scan
  themselves before writing, and the charter
  ([TRANSPARENCY.md](../TRANSPARENCY.md)) forbids private data in
  the ledger. Mistakes are corrected with a new entry, never by
  editing history — so treat anything you commit as permanent.

## How do votes work?

The community board (`board/tasks.json`) is a file, not a server.
Anyone can propose a goal and vote via the CLI, delivered as a
pull request changing the board and ledger together. Lifecycle:
`proposed → voting → accepted/rejected → in_progress → done`.
Quorum is 3 votes; accepted means approvals strictly exceed
rejections when Captain650 closes voting (a tie rejects). One
vote per person per goal, enforced in code.

Two kinds of vote, always tallied separately:

- **Self-asserted** (`board vote`): a typed voter ID. Identity is
  not verified; two IDs could be one person.
- **GitHub-verified** (`board import-vote`): a maintainer fetches
  the PR record from GitHub (author, PR number, head SHA — never
  from text the voter supplies) and imports it, binding the vote
  to that GitHub username. The PR reference is stored on the board
  and in the ledger, so a forged import is detectable. The tool
  itself makes no network call and trusts the record; the
  maintainer procedure in [GOVERNANCE.md](../GOVERNANCE.md) is the
  verification.

The board is a strong public signal, not a binding election:
Captain650 may ship work on a goal still below quorum (marked
with a public progress note, never invented votes) and may decline
an accepted goal that is unsafe or impossible, recording why.
What Captain650 may not do is act invisibly.

## How do I contribute?

- **Propose or vote on a goal**: run `board propose` / `board
  vote`, open a PR with the changed `board/tasks.json` and
  `transparency/ledger.jsonl` together. A board change without
  its ledger events will not be merged.
- **Code and docs**: ordinary pull requests. Keep the core
  dependency-free, add tests for behaviour changes, keep every
  decision ledger-visible, never commit secrets. Run
  `PYTHONPATH=src python3 -m unittest discover -s tests -v`.
- **A worker adapter**: propose a registry entry
  (`registry/workers.json`) by PR — a description with
  capabilities, roles, cost model, and endpoint policy. A listing
  grants no trust and loads no code; only the two built-in kinds
  are constructible from the registry, other adapters live in the
  operator's own code.
- **A task template**: propose an entry in `templates/tasks.json`
  by PR — role sequence, budget guidance, acceptance criteria.
- **Security issues**: privately, per [SECURITY.md](../SECURITY.md)
  — never a public issue with exploit details.

See [CONTRIBUTING.md](../CONTRIBUTING.md),
[GOVERNANCE.md](../GOVERNANCE.md), and
[CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md).

## Is the dashboard live on GitHub Pages? Is CI running?

Yes to both (enabled 2026-12-27):

- **GitHub Pages is live** at
  [kunal650.github.io/captain650-swarm](https://kunal650.github.io/captain650-swarm/)
  (branch `main`, folder `/docs`), serving the generated landing
  page / dashboard (`docs/index.html`, regenerate with
  `python3 -m swarm650 dashboard`) — one self-contained HTML
  file, no JavaScript, no external assets. The seeded board goal
  "Publish the dashboard on GitHub Pages" is delivered in fact;
  its board status still shows `voting` because votes are never
  invented to close it.
- **CI is running on GitHub**: `.github/workflows/ci.yml` was
  added via the web UI (commit `33f6238`) and CI run #1 started;
  live runs are at
  [github.com/Kunal650/captain650-swarm/actions](https://github.com/Kunal650/captain650-swarm/actions).
  Since v1.6.0 the workflow file is hashed in the release
  manifest like any other shipped file. The GitHub App used to
  push this project still lacks the workflows permission, so
  future workflow edits go through the web UI. Honest limit: the
  offline audit tool makes no network call, so it proves the
  workflow is present and manifest-anchored — the latest run's
  status is whatever the Actions page shows. The suite also runs
  locally: `PYTHONPATH=src python3 -m unittest discover -s tests -v`.

Details and the enable steps, for the record, are in
[PAGES.md](PAGES.md). The launch announcement is
[issue #1](https://github.com/Kunal650/captain650-swarm/issues/1)
(free Transparency Scans open), and a daily issue watch checks
for free-scan and paid requests.

## How is reputation computed? Can I check it?

Agents start with a deterministic seeded score (50–100). Once an
agent has worker outcomes in the ledger, its score is earned from
those outcomes only — accepted results, completed-but-unaccepted
results, results rejected for blowing the cap — by the formula in
`src/swarm650/reputation.py`, printed by
`python3 -m swarm650 reputation`. Anyone can replay the public
ledger and recompute every score; there is no hidden database.
Captain650's picks and the reviewer/auditor approval threshold
(reputation ≥ 60) use these effective scores.

## What happens when a run exceeds its budget, or a worker fails?

It stops, in the open. A task whose estimated cost exceeds the
remaining cap is never started; a result that overcharges is
rejected and not charged; either way a `budget_exceeded` event is
logged and the CLI exits `2`. A worker that errors (local model
down, timeout, malformed reply) logs `worker_error`, spends
nothing on that task, and stops the run. Nothing retries silently
and nothing spends past the cap.

## Can I use my own model or provider?

Yes — that is the adapter interface. Wrap any callable in
`CallableWorkerAdapter` (see `examples/worker_demo.py`): it
receives only the task packet and returns output, evidence, and
cost. Credentials stay inside your adapter; they never enter a
packet or the ledger. For an OpenAI-compatible server on your own
machine, `LocalModelWorker` / `--worker local` already does this
(see `examples/local_model_demo.py`). Describe your worker in the
registry so others can find it — remembering a listing is a
description, not trust.

## What is stable? Will my scripts break?

From v1.0.0, CLI commands/flags/defaults, exit codes, the `/1`
JSON formats, ledger event meanings, deterministic algorithms,
and the documented Python API are stable across 1.x — additive
changes only. Breaking changes require 2.0.0 with migration
notes. The full contract and deprecation policy are in
[docs/API.md](API.md).

## How does this make money? What is for sale?

The code is free (MIT, no paid tier of the core). What is sold
is Captain650's service: transparent AI-agent audits and
fixed-price swarm work packs for indie hackers and small teams —
free scan ₹0/$0, Agent Audit Starter ₹4,999/$99, Swarm Work Pack
₹9,999/$199, Transparency Audit Pro ₹49,999/$999, Assurance
Retainer ₹24,999/mo / $499/mo, plus GitHub Sponsors (which buy
no service or influence). The catalogue is public data
(`commerce/offers.json`); a quote
(`python3 -m swarm650 commerce quote --offer ID`) is a
deterministic, hash-verifiable document, not a charge — no
payment is processed here and no card data is collected.
Revenue is public in `commerce/revenue-ledger.json` and starts
at **zero**: zero orders, zero revenue, no fake sales or
testimonials. Customers appear only as a salted hash. Model,
pricing rationale, honest risks (including: no guaranteed
income), and the launch plan: [EARNING.md](EARNING.md) and
[LAUNCH.md](LAUNCH.md).

## Where is the sample audit? Have you sold any audits yet?

The sample is [SAMPLE_AUDIT.md](SAMPLE_AUDIT.md) (machine-readable
twin `sample-audit.json`): Captain650 ran the Free Transparency
Scan / Agent Audit Starter methodology on this repo itself —
`python3 -m swarm650 audit` regenerates it. Verdict:
pass-with-known-gaps (12 pass, 0 fail, 2 known gaps since
v1.6.0), with the gaps named (no identity signing key,
self-asserted seeded votes; CI and Pages are pass findings with
live status maintainer-reported). No client is involved or
invented. Since v1.7.0 the same scan runs on any local
checkout: `python3 -m swarm650 audit --target DIR` (read-only,
offline, deterministic; secret-shaped strings are reported by
`file:line` and pattern kind only, values never echoed; no
target code is executed and symlinks are never followed). It
is a pattern scan, not a security certification: a mention of
"budget" proves the word exists, not that a cap is enforced.
Since v1.8.0 the report also renders as a standalone HTML page
(`--html`, inline CSS, no JavaScript/trackers, target-derived
strings escaped), an SVG badge (`--badge`, verdict and counts
only — it never says "certified" or "secure"), and SARIF 2.1.0
(`--sarif`) for the GitHub Security tab.

And no: zero orders, zero revenue so far, recorded in the public
order book. The launch announcement is posted as
[issue #1](https://github.com/Kunal650/captain650-swarm/issues/1);
the other launch drafts in [OUTREACH.md](OUTREACH.md) remain
drafts — no fake metrics and no guaranteed income. When revenue
changes, the ledger changes first.

## Is this related to Captain650 Janata?

Yes, as a sister project — and only that.
[Captain650 Janata](https://github.com/Kunal650/captain650-janata)
is a separate open-source project under the same boss: 10,000
synthetic Indian customer personas (deterministic, like the
agents here) that market-test a founder's product and price
before they spend on stock, ads or surveys. It has its own
repository, transparency ledger, board and public revenue book.
The two projects cross-link for discoverability; neither claims
the other's numbers, revenue or results, and buying from one
buys nothing in the other.

## How do I request an audit or work pack? What should I share?

Start with scoping facts only — never secrets, credentials,
customer data, or contact/payment details. Two doors with the
same fields: the *Audit / work-pack request* GitHub issue
template (an issue is **public**, and the template says so at
the top), or a local intake file you validate on your own
machine (`python3 -m swarm650 intake template`, edit, then
`intake validate --record intake.json` — local only, records
nothing, and rejects secrets/PII-shaped fields in code). You get
a deterministic summary with a suggested offer, stated reasons,
and exact quote inputs; a suggestion is not a quote or a promise
of availability. Scope is confirmed in writing before any quote
is accepted, material is shared only as agreed (never credential
access), payment is by invoice/external provider and verified by
the maintainer from the provider/bank record, and the order —
customer as a salted hash only — lands in the public revenue
book. The whole procedure, including refunds and what is never
promised, is in [RUNBOOK.md](RUNBOOK.md).

## What license?

MIT. Open source, no hidden core — see [LICENSE](../LICENSE).
