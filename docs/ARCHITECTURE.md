# Architecture

## Roles
Captain650 (orchestrator/boss) → 100 squads → 100 agents per squad = 10,000.
Roles cycle through: planner, researcher, builder, reviewer, tester,
documenter, auditor, security, data, operator.

## Principles
- Lightweight agents first; expensive model workers are batched and capped.
- Separation of powers: builders cannot approve their own work; reviewers
  and auditors vote before Captain650 accepts a result.
- The ledger is the source of truth, not chat history.
- Determinism where possible, explicit seeds where randomness is used.

## Worker interface (v0.3)
A worker receives a task packet (goal, role, constraints, budget, deadline)
and returns a result packet (output, evidence, cost); both packets are
hashed into the ledger (`task_packet` / `result_packet` events). The budget
and worker name are logged in `worker_run_started` before any task runs.

Budget caps are hard and enforced in code, in integer credits: a task whose
estimated cost exceeds the remaining budget is never started, and a result
whose actual cost exceeds the cap is rejected and not charged. Either way
the run stops and logs `budget_exceeded` instead of spending.

Adapters: `MockWorker` is a deterministic dry-run worker (no model, no keys,
no network). Real providers plug in via `CallableWorkerAdapter` and are
never required. A worker only ever receives its task packet — credentials
live inside the operator-constructed adapter, never in a packet or the
ledger, and never beyond the task's scope. Acceptance requires every task
completed within budget plus a reviewer/auditor vote with the workers
excluded.

## Releases (v0.4)
`src/swarm650/release.py` builds a canonical-JSON manifest
(`transparency/release-manifest.json`): SHA-256 of every shipped file
(sorted paths), version, ledger head hash + entry count, test count.
The manifest excludes itself (its hash lives in the ledger), the ledger
file (covered by its head hash). Since v1.6.0 nothing under
`.github/` is excluded: the CI workflow (added to GitHub via the
web UI on 2026-12-27) is hashed like any other shipped file. The manifest hash is appended to
the ledger as a `release` event; regeneration is idempotent, so builds
are reproducible byte-for-byte. `release --verify` recomputes everything
and fails loudly on any mismatch.

This is a hash-chain anchor, not an identity signature: no private key
exists yet, and none is claimed. A future signing key signs the same
manifest hash and is verified alongside the ledger anchor.

## Community task board (v0.5)
`src/swarm650/board.py` keeps the board as data in the repo
(`board/tasks.json`, canonical JSON with the rules recorded in the
file). There is no server: proposals and votes arrive as CLI runs,
reviewed as pull requests that change the board and the ledger
together. Goal IDs are deterministic (SHA-256 of proposer + normalized
title). Lifecycle: proposed → voting (first vote) → accepted/rejected
(Captain650 closes; quorum 3, strict majority, tie rejects) →
in_progress (Captain650 dispatches through the v0.3 budget-capped
worker run) → done (only when the swarm's reviewer/auditor vote
accepts the run; otherwise the goal stays in_progress with the failed
result recorded and can be re-dispatched). Every proposal, vote,
transition, dispatch and linked result is a ledger event
(`board_goal_proposed`, `board_vote_cast`, `board_status_changed`,
`board_voting_closed`, `board_dispatched`, `board_result_linked`), so
board edits without matching ledger events are detectable.

Voter identity is the known weak point, stated plainly: voter IDs are
self-asserted strings. One-vote-per-ID is enforced, personhood is not.
The format does not need to change to fix this — `voter` stays a
string; a future version binds it to the GitHub username on the pull
request that casts the vote, and signed votes can follow.

## Local-model worker, earned reputation, audit guide (v0.6)
`LocalModelWorker` in `src/swarm650/workers.py` is the first real-model
adapter example: an OpenAI-compatible chat endpoint on the operator's
own machine (Ollama-style, `http://localhost:11434/v1`), standard
library `urllib` only, with a timeout and credit cost estimation that
reserves room for the full reply. The host must be loopback unless the
operator explicitly allows remote; only the task prompt is sent, only
to that endpoint; an optional API key travels as a header to that
endpoint and nowhere else. Transport is injectable, so tests mock HTTP
and never touch the network. Any worker failure (unreachable, timeout,
malformed reply) is caught by the orchestrator, logged as
`worker_error`, and stops the run with nothing charged for that task.

`src/swarm650/reputation.py` replays the ledger into earned scores:
accepted results, completed-but-unaccepted results, and
rejected-over-cap results per agent, combined by the documented
formula in that module. Agents with outcomes are scored by outcomes
alone; agents without keep their seeded score. `Captain650` applies
earned scores at construction, so picks and the reviewer/auditor
approval threshold (`reputation >= 60`) use effective scores. A
budget stop before a task starts never counts against the agent.

Board progress notes (`Board.note`, `board note` CLI) append a public
note to a goal and a `board_note_added` ledger event without changing
status or tally — the honest way to mark shipped work on a goal still
below quorum. `docs/AUDIT.md` ties it together: a stranger's
five-minute verification of roster, chain, manifest, budget caps,
board votes, and reputation, with exact expected outputs.

## Verified votes, moderation, governance (v0.7)
`Board.import_verified_vote` in `src/swarm650/board.py` imports a
GitHub PR record (author, PR number, goal, choice, head SHA) fetched
by a maintainer from GitHub; the vote is stored with
`identity: "github-verified"` plus the PR reference, and the
`board_vote_cast` ledger event carries the same fields, so verified
and self-asserted votes are distinguishable in both the board file
and the chain. `tally()` reports the two kinds separately (legacy
votes without an identity field count as self-asserted). The tool
makes no network call and trusts the record — GOVERNANCE.md's fetch
procedure is the verification, and the stored PR number + head SHA
make a forged import detectable. Double voting is checked
case-insensitively across both kinds, and a PR number can import at
most one vote board-wide.

Moderation limits (title/description/note lengths, duplicate open
goals by normalized title, max open goals per proposer) live as
constants in `board.py` and are written into the board file's rules
on every save. GOVERNANCE.md, SECURITY.md and CODE_OF_CONDUCT.md
document the human side; `.github/` templates are ordinary shipped
files in the release manifest — only `.github/workflows/ci.yml`
remains excluded, because it is not published yet.

## Benchmarks and public data exports (v0.8)
`src/swarm650/benchmark.py` measures the four hot paths at
advertised scale — 10,000-agent roster generation, ledger
verification (public ledger + a synthetic 1,000-entry chain in a
temp directory), 1,000 mock tasks dispatched under a hard budget
cap with task/result packets hashed into a throwaway ledger, and
reputation replay applied to the full roster — and prints JSON.
Work is deterministic (counts, roster hash, credits spent);
timings are wall clock and machine-dependent, so tests assert
structure and counts, never timing thresholds. Benchmarks never
write to the public ledger. `docs/PERFORMANCE.md` documents the
methodology and one dated example run.

`src/swarm650/export.py` builds the public state (roster summary
with squads/roles/reputation leaders, board goals with tallies,
ledger summary) field-by-field from public sources, scans it
recursively for secrets-shaped field names and refuses to write
if one appears, then writes deterministic `export.json` plus CSV
tables (sorted keys/rows, fixed columns). Exporting is read-only
and byte-identical for identical state; generated exports are not
shipped files, so they belong outside the repo tree.

## Worker registry and task templates (v0.9)
`registry/workers.json` is the public worker catalogue and
`src/swarm650/registry.py` validates and selects from it. An entry
carries name, kind, capabilities, roles, cost model, endpoint
policy, maintainer, implementation pointer, and whether an operator
key is needed — never the key itself: validation rejects
secrets-shaped field names (the same marker list as the v0.8 export
scan) and secret-shaped values (API-key patterns, PEM headers,
bearer tokens, URLs with embedded passwords, secret assignments),
unknown or missing fields, unknown roles/kinds, inconsistent cost
ranges, and a loopback-only policy with a remote default endpoint.
Selection (`registry select`, `work --registry-worker`,
`template run --registry-worker`) filters by name/role/capability,
refuses a worker whose cheapest task exceeds the budget, and
refuses a non-loopback endpoint without explicit operator opt-in
that the entry's policy permits; survivors order no-network first,
then by name, so selection is deterministic. Only `builtin-dry-run`
and `local-model` entries are constructible from registry data —
other kinds are descriptions an operator implements in their own
code. The registry is data: it loads no code, grants no trust, and
cannot weaken the orchestrator's hard budget cap or the
local-model loopback check, which run again at execution time. The
selection is recorded in the `worker_run_started` ledger event.

`templates/tasks.json` holds versioned task plans and
`src/swarm650/templates.py` validates, instantiates and runs them.
A template is a role sequence with budget guidance (suggested
covers the mock worker's worst case) and acceptance criteria;
validation mirrors the registry's (known fields only, valid roles,
sane budgets, secrets scan). Instantiation is a pure function —
same template + goal, same plan, identified by the template's
canonical-JSON SHA-256 — and records nothing. Running a template
passes its role sequence to the orchestrator as a custom task plan
and appends a `template_instantiated` event (ID, version, hash,
goal, budget, worker, criteria) before `worker_run_started`; the
decision event carries the template ID and version. Budget cap,
worker exclusion from the vote, and Captain650's final call are
unchanged; acceptance criteria are public record, and the mock
worker honestly does not evaluate them.

## Stability milestone (v1.0)
`docs/API.md` is the public contract: CLI commands/flags/defaults,
exit codes (0 success/accepted, 1 verification or I/O failure, 2
usage/validation error or unaccepted run), the `/1` JSON formats,
the ledger event catalogue, deterministic algorithms, and the
documented Python API — stable across 1.x, additive changes only,
with a deprecation policy. `docs/FAQ.md` states the honest limits
in one place — GitHub Pages live at
kunal650.github.io/captain650-swarm and CI running on GitHub
since 2026-12-27, with the remaining known gaps (no identity
signing key, self-asserted seeded votes) still named.

Board dispatch composes the v0.9 pieces: `Board.dispatch` accepts
a template ID and registry worker-selection metadata, validates
the template before changing board or ledger, defaults the budget
to the template's suggested credits, and records the template in
`board_dispatched`, the run, and the linked board result.
`examples/end_to_end.py` exercises the full loop — propose, vote,
close, dispatch via template + registry worker, reputation,
export — against a throwaway board/ledger with deterministic
output (`docs/END_TO_END.md`).

## Adversarial simulation (v1.1)
`src/swarm650/simulate.py` attacks the system's own safety
properties in throwaway state: hostile workers (overcharge,
mismatched result, mid-run crash, estimate failure), budget
exhaustion, vote ties, quorum failure, duplicate votes across both
identity kinds, duplicate PR imports, secrets injected into the
worker registry, and ledger mid-chain edits, reordering,
truncation, and full-history rewriting with recomputed hashes.
Scenarios are deterministic per seed, report expected vs observed
as JSON (`captain650-swarm-simulation/1`), and never touch the
public board or ledger. The exercise exposed the chain's honest
limit — truncation and rewriting are self-consistent and invisible
to `verify` alone — so v1.1 adds anchored verification
(`ledger.verify_anchored`, CLI `verify --expect-head/--expect-entries`)
comparing head hash and entry count against a published anchor.
Methodology and an actual run: docs/SIMULATION.md.

## Earning engine (v1.2)
`commerce/offers.json` is the validated public offer catalogue
and `src/swarm650/commerce.py` is the bookkeeping: catalogue
validation (exact fields, non-negative whole-rupee/dollar prices
in INR and USD, deliverables/limits/terms required, the registry
secrets scan plus a PII scan), a deterministic quote engine
(canonical-JSON quote + SHA-256, 14-day validity, taxes/fees
explicitly excluded, sponsor-chosen offers unquotable), and the
order book over `commerce/revenue-ledger.json`. The revenue
ledger ships empty — zero orders, zero revenue, labelled as
such. Orders carry offer, currency, amount, quantity, quote hash
and a salted customer hash, never identity: PII-shaped fields
and email-shaped values are rejected before writing, the amount
must equal the public catalogue total, and the lifecycle
(`quoted → paid → delivered`, `refunded` after payment/delivery,
`cancelled` only from quoted) is enforced with a dated history.
Revenue (gross/refunds/net per currency and offer) is a pure
function of the book. The module processes no payments and makes
no network call; recording `paid` is a maintainer act after
verifying the receipt outside the repo, documented in
docs/EARNING.md alongside pricing rationale and honest risks,
with the 30-60-90 day plan in docs/LAUNCH.md. The dashboard
renders offers and the computed revenue (zero, stated as zero)
from the same files.

## Sample audit and outreach kit (v1.3)

`src/swarm650/audit.py` is the audit methodology as code: it
re-checks the public artifacts the rest of the system produces —
roster hash, ledger chain, release manifest, budget-cap runs in
throwaway state, board tallies against ledger vote events, the
adversarial simulation, registry/template validation, offer and
quote recomputation with the public revenue summary, reputation
replay, and a throwaway public export — and emits a deterministic
report (`captain650-swarm-audit-report/1`) of findings with
status, severity, observed values, evidence commands and
recommendations, plus a canonical-JSON `report_sha256`. Known
gaps (CI, Pages, identity signing, self-asserted votes) are
findings of their own, never folded into a pass. It makes no
network call and writes nothing to the public board or ledger.
`docs/SAMPLE_AUDIT.md` + `docs/sample-audit.json` are its output
on this repo — a labelled self-audit sample for the earning
engine, no invented client — and `docs/OUTREACH.md` holds the
matching launch drafts (the launch announcement is posted as
issue #1; the rest remain drafts).
The dashboard renders a pointer section from the same claims.

## Landing page and dashboard (v1.4)

`src/swarm650/dashboard.py` renders `docs/index.html` as a landing
page first and a dashboard second: an honest hero (10,000
deterministic lightweight agents, not LLMs), key public numbers,
offers/pricing and public revenue from `commerce/`, the published
sample-audit verdict with its known gaps from
`docs/sample-audit.json` (new additive `--sample-audit` flag), board
goals with tallies, roster/reputation/registry/template detail, and
the full ledger table with its verification status. It is one
self-contained file: semantic, accessible HTML (skip link, labelled
sections, table captions, visible focus, light/dark contrast), no
JavaScript, and no external assets, fonts or trackers — the only
absolute URLs are `github.com/Kunal650` links (this repo, its docs,
and the separate sister project Captain650 Janata), which tests
enforce. Regeneration from the same repo state is byte-identical.
The page is live on GitHub Pages at
kunal650.github.io/captain650-swarm (branch `main`, folder
`/docs`) and CI is running on GitHub; `docs/PAGES.md` records how
both were enabled and the honest limits of the offline claims.
A daily issue watch checks the repo for free-scan and paid
requests (launch announcement: issue #1).

## Client intake and delivery runbook (v1.5)

`src/swarm650/intake.py` is the earning engine's front door: a
strict scoping schema (`captain650-swarm-intake/1` — requested
offer or `not-sure`, intent, currency, workflow count, team-size
band, stack, shareable material, records/budget controls today,
timeline, short goal summary, bounded constraints, two required
acknowledgements) validated with the same secrets scan as the
registry and the commerce PII scan, plus a phone/card-shaped
digit-sequence check on free text. There is no identity field to
fill in. `summarize_intake` is a pure function of the intake and
the public offer catalogue: deterministic suggested offer with
stated reasons (requested offer kept and sized by the catalogue's
per-unit workflow limits; otherwise intent/scope rules), exact
quote inputs, readiness warnings, and next steps. It records
nothing and makes no network call; the CLI (`intake
template|validate`, `--record PATH|-`) is additive. The GitHub
issue template mirrors the fields for public starts, with the
public-issue warning, and its embedded JSON example is tested
against the validator so the two doors cannot drift.
`docs/RUNBOOK.md` documents the maintainer procedure the code
cannot enforce: scope in writing, quote, external payment
verification from the provider/bank record, order recording,
delivery checklist and time budgets, refunds — and what is
never promised. The dashboard offers section links both.

## Truth update (v1.6)

No new machinery: the docs and the sample audit stop claiming
gaps that closed on 2026-12-27. The audit's CI finding
(`gap-ci-not-running`, ID retained for 1.x stability) passes when
`.github/workflows/ci.yml` is present and hashed in the release
manifest (the manifest exclusion was removed in
`src/swarm650/release.py`); the Pages finding
(`gap-dashboard-not-published`, same ID stability) passes when
`docs/index.html` is present,
recording the live URL
`https://kunal650.github.io/captain650-swarm/` as
maintainer-reported — the audit still makes no network call and
claims nothing about the latest CI run. Verdict stays
pass-with-known-gaps (12 pass, 0 fail, 2 known gaps: no identity
signing key, self-asserted seeded votes). The dashboard links the
live Pages URL, the Actions page, and launch issue #1; its
external-URL allowlist is `github.com/Kunal650` plus its own
`kunal650.github.io/captain650-swarm` address.

## Target audit and scan renderings (v1.7–v1.8)

`src/swarm650/target_audit.py` runs the free Transparency Scan on
any local directory: read-only, offline, deterministic pattern
checks, no target code executed, symlinks never followed, secret
values never copied into the report. `src/swarm650/audit_render.py`
renders either audit report (self or target) three ways for
clients: standalone accessible HTML (inline CSS, no JavaScript
or external assets, all report-derived strings escaped), a
shields-style SVG badge (verdict and counts only, no
certification claim), and SARIF 2.1.0 for the GitHub Security
tab (non-pass findings as results, locations where observed).
Renderings are pure functions of the report dict, so they inherit
its determinism and its honest limits.
