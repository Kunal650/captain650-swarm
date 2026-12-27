# Roadmap

- [x] v0.1 Deterministic 10,000-agent roster
- [x] v0.1 Hash-chained public transparency ledger
- [x] v0.1 Captain650 orchestrator + CLI + tests + CI
- [x] v0.2 Public web dashboard (roster, ledger, assignments) — `python3 -m swarm650 dashboard`
- [x] v0.3 Model-backed worker adapters with budget caps — `python3 -m swarm650 work --goal "..." --budget 100` (deterministic mock worker; real providers plug in as adapters)
- [x] v0.4 Signed releases and reproducible builds — `python3 -m swarm650 release` / `release --verify` (canonical manifest, ledger-anchored hash; tamper-evident, not an identity key yet)
- [x] v0.5 Community task board: public goals, public votes — `python3 -m swarm650 board propose|vote|list|close|dispatch` (file-based board in `board/tasks.json`, quorum 3, strict majority, ledger-logged; voter IDs self-asserted for now)

## v0.6+ (chosen by Captain650, open to board votes)

- [ ] Verified voter identity: bind board voter IDs to GitHub usernames via the PR that casts the vote
- [ ] Publish the dashboard on GitHub Pages and get CI running (needs the workflows permission)
- [ ] Real release signing key (Ed25519) signing the existing manifest hash
- [ ] Local-model worker adapter example, still zero required dependencies
- [ ] Agent reputation earned from ledger outcomes, not just the deterministic starting score
- [ ] Board moderation: duplicate/spam goal handling with ledger-visible decisions
