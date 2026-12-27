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

## Worker interface (roadmap)
A real worker receives a task packet (goal, constraints, budget, deadline),
returns a result packet (output, evidence, cost), and both packets are hashed
into the ledger. Workers never get credentials beyond their task scope.
