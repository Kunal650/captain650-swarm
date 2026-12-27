# Changelog

All notable changes to Captain650 Swarm. Versions are anchored in the
public transparency ledger from v0.4 onward; see
`transparency/release-manifest.json` and `python3 -m swarm650 release --verify`.

## v1.2.0 — Earning engine

Additive only, per the 1.x stability promise: one new command
group, three new formats, no changed meanings. The open-source
core stays free; what is sold is Captain650's service.

- Offer catalogue (`commerce/offers.json`,
  `captain650-swarm-offers/1`, `python3 -m swarm650 commerce
  offers [--validate]`): affordable transparent AI-agent audits
  and fixed-price swarm work packs for indie hackers and small
  teams, India-first INR + global USD — Free Transparency Scan
  ₹0/$0, Agent Audit Starter ₹4,999/$99 (48 hours), Swarm Work
  Pack ₹9,999/$199, Transparency Audit Pro ₹49,999/$999,
  Assurance Retainer ₹24,999/mo / $499/mo, GitHub Sponsors
  (sponsor-chosen, buys no service or influence). Each offer
  carries deliverables, limits, turnaround, and
  refund/cancellation terms; validation rejects secrets-shaped
  and PII-shaped fields/values, negative prices, and missing
  deliverables.
- Deterministic quote engine (`commerce quote --offer ID
  [--currency INR|USD] [--quantity N] [--issued-on DATE]`,
  `captain650-swarm-quote/1`): the quote snapshots price,
  deliverables and terms, states a 14-day validity window, and
  carries a SHA-256 over its canonical JSON that anyone can
  recompute. Taxes/fees are explicitly not included and no rate
  is invented. A quote is not a charge: no payment is processed
  here and no card data is collected.
- Privacy-safe order book + public revenue ledger
  (`commerce/revenue-ledger.json`,
  `captain650-swarm-revenue-ledger/1`, `commerce revenue`,
  `commerce orders list|record|transition`): ships at **zero**
  orders and zero revenue — no fake sales, customers, or
  testimonials. Lifecycle `quoted → paid → delivered`
  (refunded after paid/delivered, cancelled only from quoted);
  revenue (gross/refunds/net per currency and offer) is computed
  from the book, quoted/cancelled never counting. Customers are
  recorded only as a salted SHA-256 hash; names, emails and
  other PII are rejected in code. Recording `paid` requires the
  explicit catalogue amount, quote hash and customer hash, and
  — same honesty pattern as verified votes — the maintainer
  verifies the receipt outside the repo first; the tool
  processes no payments.
- Docs: `docs/EARNING.md` (model, pricing rationale, maintainer
  payment-recording procedure, honest risks — no guaranteed
  income) and `docs/LAUNCH.md` (30-60-90 day no-spam launch
  plan). Dashboard gained an offers + public-revenue section
  (revenue at zero, stated as zero). README, roadmap,
  architecture, transparency charter, API contract, FAQ and
  audit guide updated (new commerce section, exact outputs
  re-run). 109 tests.

## v1.1.0 — Adversarial/chaos simulation

Additive only, per the 1.x stability promise: one new command, two
new optional flags, one new format, no changed meanings.

- Adversarial simulation (`src/swarm650/simulate.py`,
  `python3 -m swarm650 simulate [--seed TEXT] [--agents N]
  [--scenario NAME]...`): fifteen deterministic seeded scenarios
  attack the safety claims in throwaway state — overcharging,
  mismatched, crashing and quote-failing workers; budget
  exhaustion; vote ties, quorum failure, duplicate votes across
  both identity kinds, duplicate PR imports; secrets-shaped fields
  and values injected into the worker registry; ledger mid-chain
  edits, reordering, truncation and full-history rewriting with
  recomputed hashes. Machine-readable JSON
  (`captain650-swarm-simulation/1`) with expected vs observed per
  scenario; exit 0 iff every property held. The public board and
  ledger are never touched; the same seed is byte-identical
  anywhere. Methodology and an actual run: `docs/SIMULATION.md`.
- Anchored ledger verification (`verify --expect-head HASH
  --expect-entries N`, `ledger.verify_anchored` / `head_hash`):
  the simulation states the honest limit plainly — truncating the
  ledger tail or rewriting history with fresh hashes leaves a
  chain that verifies on its own. Those attacks are detected only
  against an anchored head hash / entry count published elsewhere
  (release manifest, dashboard, saved copy); the new flags make
  that comparison one command, naming each mismatch.
- Dashboard gained an adversarial-simulation section; README,
  roadmap, architecture, transparency charter, API contract and
  audit guide updated (new simulation section, exact outputs
  re-run). 97 tests.

## v1.0.0 — Stability milestone

The journey: v0.1 registered 10,000 deterministic agents under
Captain650 with a hash-chained public ledger; v0.2 made it visible
(dashboard); v0.3 let real workers plug in under hard budget caps;
v0.4 anchored every release in the ledger; v0.5 opened the
community task board; v0.6 added the audit guide, a local-model
worker, and earned reputation; v0.7 bound votes to GitHub
usernames and wrote the governance down; v0.8 proved scale with
benchmarks and public exports; v0.9 catalogued workers and task
templates as public data. v1.0.0 freezes that surface and says
exactly what is and is not live.

- Public API contract (`docs/API.md`): every CLI command, flag,
  default, output shape, and exit code; every JSON format (ledger
  events, board, registry, templates, release manifest, export,
  benchmark, packets); the documented Python API; a 1.x stability
  promise (additive changes only; breaking changes require
  2.0.0, a `/2` format identifier, and migration notes) and a
  deprecation policy. Everything stated was verified by running
  the commands against this release.
- Honest FAQ (`docs/FAQ.md`): not 10,000 LLMs, what transparency
  proves and does not prove, costs (credits are not money),
  privacy (nothing leaves the machine by default), how votes and
  contributions work, and plainly: GitHub Pages is not enabled
  and CI is not running on GitHub yet (the workflow file cannot
  be pushed with the current app permissions).
- End-to-end example (`examples/end_to_end.py`, walkthrough
  `docs/END_TO_END.md`): propose → vote → close → dispatch via
  template + registry worker under the hard cap → earned
  reputation → export, in a throwaway directory, deterministic
  output documented exactly. The real board and ledger are never
  touched.
- Board dispatch composes templates and the registry:
  `board dispatch --template ID --registry-worker NAME` (budget
  defaults to the template's suggested credits; selection and
  template are validated before anything is logged; the result
  linked on the board carries the template identity).
- Consistent CLI exit codes for the freeze: `verify` on a missing
  or malformed ledger prints `{"valid": false, ...}` and exits 1
  (no traceback); validation errors exit 2 with
  `{"error": ...}` on stderr; I/O errors exit 1; `board dispatch`
  exits 2 when the dispatched run was not accepted, like `work`
  and `template run` already did.
- Consistency pass: README status, roadmap, architecture,
  transparency charter, audit guide (new end-to-end section,
  exact outputs re-run), dashboard and release manifest
  regenerated.

## v0.9.0 — Worker plugin registry and task template library

- Worker plugin registry (`registry/workers.json`,
  `src/swarm650/registry.py`, `python3 -m swarm650 registry
  list|validate|select`): a public catalogue of worker adapters —
  name, kind, capabilities, roles served, cost model, endpoint
  policy, maintainer — proposed and reviewed by pull request like
  everything else. The shipped registry honestly describes the two
  built-in workers (`mock`, `local-model`). Validation rejects
  secrets-shaped field names and secret-shaped values, unknown
  fields/roles/kinds, and inconsistent cost or endpoint policies:
  the registry must never carry a credential. Selection by
  role/capability is deterministic (no-network first, then name),
  refuses a worker whose cheapest task exceeds the budget, and
  refuses a non-loopback endpoint without explicit operator opt-in
  the entry's policy permits. A listing grants no trust and loads
  no code: only the built-in kinds are constructible from registry
  data, and the hard budget cap and loopback check are enforced
  again at run time. `work --registry-worker NAME` runs a selected
  worker and records the selection in the ledger.
- Task template library (`templates/tasks.json`,
  `src/swarm650/templates.py`, `python3 -m swarm650 template
  list|show|instantiate|run`): five versioned public plans
  (research brief, code review, test plan, doc draft, audit
  checklist), each a role sequence with budget guidance and
  acceptance criteria. Templates are validated data (including the
  secrets scan) and deterministic — same template + goal, same
  plan, identified by the template's SHA-256. `instantiate` prints
  the plan and records nothing; `run` executes it through
  Captain650 under the hard budget cap and writes a
  `template_instantiated` ledger event before the run starts.
  Acceptance still needs every task completed within budget plus
  the reviewer/auditor vote; the mock worker does not evaluate the
  acceptance criteria, and no template bypasses the cap, the vote,
  or Captain650.
- The orchestrator accepts a custom task plan (how templates run)
  and records template/selection metadata in the ledger; the
  dashboard gained a worker-registry and task-templates section.

## v0.8.0 — Scale proof and public data exports

- Benchmark command (`python3 -m swarm650 benchmark`,
  `src/swarm650/benchmark.py`): machine-readable JSON measuring
  roster generation for all 10,000 agents, ledger verification
  throughput (public ledger plus a synthetic 1,000-entry chain),
  1,000 deterministic mock tasks dispatched under a hard budget
  cap with every packet hashed into a throwaway ledger, and
  reputation replay applied to the full roster. The work is
  deterministic (counts, roster hash, credits spent identical
  everywhere); timings are honest wall clock and vary by machine.
  Benchmarks never write to the public ledger, and tests assert
  counts/structure, never timing thresholds.
- Performance doc (`docs/PERFORMANCE.md`): methodology, what is
  and is not measured (coordination cost, not model inference),
  and one dated example run from the machine that built v0.8.0.
- Public data exports (`python3 -m swarm650 export --out DIR`,
  `src/swarm650/export.py`): deterministic `export.json` plus five
  CSV tables (roster squads/roles, reputation leaders, board
  goals with verified/self-asserted tallies, ledger event
  counts). Same state, identical bytes. The export is built from
  public sources only and scans itself for secrets-shaped field
  names, refusing to write if one appears. Generated exports are
  not shipped files; export outside the repo.
- Dashboard gained a benchmarks/exports section pointing at the
  two commands.

## v0.7.0 — Verified votes, board moderation, governance

- GitHub-verified votes (`board import-vote --record pr.json`): a
  maintainer imports a PR record fetched from GitHub (author login,
  PR number, goal ID, choice, head SHA); the vote is bound to that
  GitHub username, with the PR reference stored on the board and in
  the `board_vote_cast` ledger event. Tallies, the dashboard and
  `board list` report verified and self-asserted votes separately.
  One person, one vote across both kinds (case-insensitive); one PR
  imports at most one vote; mismatched records (wrong repo, claimed
  voter ≠ PR author, malformed login/SHA) are rejected. Honest
  scope: the tool trusts the record and makes no network call — the
  maintainer fetch procedure in GOVERNANCE.md is the verification.
  Delivers a seeded board goal (shipped while still voting; see the
  progress note on the goal).
- Board moderation enforced in code: title 3–120 chars, description
  ≤ 2000, notes ≤ 1000, duplicate open goals rejected for any
  proposer, at most 5 open goals per proposer. Limits are recorded
  in the board file's rules.
- Community files: GOVERNANCE.md (Captain650 boss role, board
  lifecycle, verified-vote procedure, moderation), SECURITY.md
  (private vulnerability reporting), CODE_OF_CONDUCT.md, and
  `.github/` issue templates + PR template. Templates are shipped
  files in the release manifest (only the unpublished CI workflow
  is excluded).

## v0.6.0 — Audit guide, local-model worker, earned reputation

- Five-minute public audit guide (`docs/AUDIT.md`): exact commands and
  expected outputs for roster determinism, the ledger chain, the
  release manifest, budget caps, board votes, and earned reputation.
  Delivers a seeded board goal (shipped while still voting — see the
  progress note on the goal; no votes were faked to close it).
- Local-model worker adapter (`LocalModelWorker`, `--worker local`):
  OpenAI-compatible endpoint on the operator's own machine (e.g.
  Ollama), standard library only, loopback-only by default, timeout,
  credit cost estimation, graceful `worker_error` failure that spends
  nothing. Only the task prompt goes to the operator-configured
  endpoint; tests mock the HTTP layer. Delivers a seeded board goal.
- Earned reputation (`src/swarm650/reputation.py`,
  `python3 -m swarm650 reputation`): agents with worker outcomes in
  the ledger are scored from those outcomes by a documented formula,
  replayable by anyone; seeded scores remain only for agents with no
  track record. Picks and reviewer/auditor approvals use effective
  scores.
- Board progress notes (`board note`): shipped work can be marked on
  a goal honestly, in the board and the ledger, without changing its
  status or tally.

## v0.5.0 — Community task board

- Public task board in `board/tasks.json`: anyone can propose a goal
  (`board propose`, deterministic goal IDs) and vote (`board vote`);
  outsiders do it by pull request with the changed board + ledger.
- Lifecycle `proposed → voting → accepted/rejected → in_progress →
  done`; quorum 3, accepted iff approvals strictly exceed rejections
  at close (tie rejects). One vote per voter ID per goal, enforced
  in code. Every proposal, vote, transition and dispatch result is
  appended to the transparency ledger.
- Captain650 remains boss: only Captain650 closes voting and
  dispatches accepted goals through the budget-capped worker run;
  the result is linked back onto the board entry.
- Honest scope: voter IDs are self-asserted strings, not verified
  identity — tallies are a public signal. Upgrade path (GitHub
  usernames via PR, signed votes later) is a seeded board goal.
- Board seeded with four real starter goals for the swarm itself;
  dashboard (`docs/index.html`) now shows the board with tallies.

## v0.4.0 — Signed releases and reproducible builds

- Release manifest (`transparency/release-manifest.json`): canonical JSON
  with the SHA-256 of every shipped file, the version, the ledger head
  hash + entry count, and the test count. Anyone can recompute it
  byte-for-byte; generating twice yields identical bytes.
- The manifest's SHA-256 is anchored in the hash-chained transparency
  ledger as a `release` event. Honest scope: this is tamper evidence,
  not a cryptographic identity signature — there is no private key yet.
  A real signing key would sign that same manifest hash later; see
  `src/swarm650/release.py`.
- CLI: `python3 -m swarm650 release` generates the manifest and ledger
  anchor; `python3 -m swarm650 release --verify` fails loudly (exit 1,
  naming every mismatch) if any shipped file changed, went missing, or
  was added after the release.
- Tests for manifest determinism, reproducibility, tamper detection,
  the ledger release event, and CLI exit codes.

## v0.3.0 — Worker adapters with budget caps

- Model-backed worker adapters behind a task-packet / result-packet
  interface; both packets are hashed into the transparency ledger.
- Hard budget caps in integer credits, enforced before a task runs and
  when its result returns; overruns stop the run and log
  `budget_exceeded` instead of spending.
- Deterministic `mock` worker (no model, no keys, no network) so demos
  and tests run anywhere; real providers plug in as adapters and are
  never required. Credentials never enter a packet or the ledger.
- CLI: `python3 -m swarm650 work --goal "..." --budget 100`.

## v0.2.0 — Public dashboard

- `python3 -m swarm650 dashboard` generates `docs/index.html`: the
  10,000 agents across 100 squads and 10 roles, task assignments, and
  the transparency ledger with its chain verified. GitHub Pages-ready.

## v0.1.0 — Captain650 Swarm

- Deterministic roster of 10,000 lightweight agents (100 squads × 100,
  10 roles), reproducible from a seed.
- Captain650 orchestrator: decomposes goals, assigns specialist agents,
  builders cannot approve their own work, reviewers/auditors vote.
- Append-only, hash-chained public transparency ledger
  (`transparency/ledger.jsonl`) with a verify command.
- Zero dependencies (Python 3.11+ standard library only), MIT license,
  transparency charter, architecture and roadmap docs, tests, CI config.
