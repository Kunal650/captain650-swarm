# Contributing

- Keep the core dependency-free unless a proposal explains why not.
- Every behaviour change needs a test.
- Every orchestration decision must be ledger-visible.
- Never commit secrets or private data. The ledger is public by design.
- Run: `PYTHONPATH=src python3 -m unittest discover -s tests -v`
- Propose or vote on a goal: run `python3 -m swarm650 board propose`
  or `board vote`, then open a PR with the changed `board/tasks.json`
  and `transparency/ledger.jsonl` together — a board change without
  its ledger events will not be merged.
- Voting: a vote in a PR (description states `Vote: G-... approve`)
  can be imported as github-verified by a maintainer — see the
  procedure in GOVERNANCE.md. Self-asserted `board vote` still works;
  the two kinds are tallied separately, one vote per person total.
- Board moderation is enforced in code (length limits, no duplicate
  open goals, max 5 open goals per proposer). Security issues go
  through SECURITY.md, never a public issue with details. See
  GOVERNANCE.md and CODE_OF_CONDUCT.md.
- The public API is frozen for 1.x: CLI, exit codes, and JSON
  formats change additively only — see docs/API.md before
  proposing a change to any of them. New here? docs/FAQ.md and
  docs/END_TO_END.md are the fastest honest tour.
