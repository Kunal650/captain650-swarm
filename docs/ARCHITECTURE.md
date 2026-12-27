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
file (covered by its head hash), and `.github/workflows/ci.yml` (not
published yet — workflows permission). The manifest hash is appended to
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
string; v0.6 binds it to the GitHub username on the pull request that
casts the vote, and signed votes can follow.
