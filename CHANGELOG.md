# Changelog

All notable changes to Captain650 Swarm. Versions are anchored in the
public transparency ledger from v0.4 onward; see
`transparency/release-manifest.json` and `python3 -m swarm650 release --verify`.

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
