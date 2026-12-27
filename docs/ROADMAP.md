# Roadmap

- [x] v0.1 Deterministic 10,000-agent roster
- [x] v0.1 Hash-chained public transparency ledger
- [x] v0.1 Captain650 orchestrator + CLI + tests + CI
- [x] v0.2 Public web dashboard (roster, ledger, assignments) — `python3 -m swarm650 dashboard`
- [x] v0.3 Model-backed worker adapters with budget caps — `python3 -m swarm650 work --goal "..." --budget 100` (deterministic mock worker; real providers plug in as adapters)
- [x] v0.4 Signed releases and reproducible builds — `python3 -m swarm650 release` / `release --verify` (canonical manifest, ledger-anchored hash; tamper-evident, not an identity key yet)
- [x] v0.5 Community task board: public goals, public votes — `python3 -m swarm650 board propose|vote|list|close|dispatch` (file-based board in `board/tasks.json`, quorum 3, strict majority, ledger-logged; voter IDs self-asserted for now)

- [x] v0.6 Five-minute public audit guide — `docs/AUDIT.md` (seeded board goal, shipped while still voting; see the note on the goal)
- [x] v0.6 Local-model worker adapter example, zero required dependencies — `python3 -m swarm650 work --worker local` (loopback-only by default; seeded board goal, shipped while still voting)
- [x] v0.6 Agent reputation earned from ledger outcomes — `python3 -m swarm650 reputation` (seeded score only until an agent has a track record)
- [x] v0.6 Board progress notes — `board note` marks shipped work without faking votes or closing goals below quorum

- [x] v0.7 Verified voter identity tooling — `board import-vote` binds a vote to the GitHub username on the PR that cast it; verified and self-asserted tallied separately (seeded board goal, shipped while still voting; maintainer fetch procedure in GOVERNANCE.md)
- [x] v0.7 Board moderation — length limits, duplicate open goals rejected, open-goal rate limit per proposer, all enforced in code
- [x] v0.7 Community-ready repo — GOVERNANCE.md, SECURITY.md, CODE_OF_CONDUCT.md, issue/PR templates

- [x] v0.8 Scale proof — `python3 -m swarm650 benchmark` (10,000-agent roster, ledger verification throughput, 1,000 budget-capped mock tasks, reputation replay; deterministic work, honest timings; docs/PERFORMANCE.md)
- [x] v0.8 Public data exports — `python3 -m swarm650 export --out DIR` (deterministic JSON + CSV of roster summary, board state, ledger summary; secrets-shaped fields refused)

## v0.9+ (chosen by Captain650, open to board votes)

- [ ] Publish the dashboard on GitHub Pages and get CI running (needs the workflows permission)
- [ ] Real release signing key (Ed25519) signing the existing manifest hash
- [ ] Signed votes (cryptographic, beyond GitHub-PR binding)
- [ ] Reputation-weighted reviewer votes, with the weighting itself ledger-visible
