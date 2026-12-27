# Adversarial / chaos simulation (v1.1)

Safety claims are only worth what survives an attacker. `simulate`
is that attacker, on a leash: fifteen deterministic scenarios attack
the budget cap, the vote rules, the worker registry, and the
transparency ledger — against **throwaway state** in a temporary
directory. The public board (`board/tasks.json`) and ledger
(`transparency/ledger.jsonl`) are never touched; the command does
not even take their paths.

```bash
PYTHONPATH=src python3 -m swarm650 simulate
PYTHONPATH=src python3 -m swarm650 simulate --seed my-seed
PYTHONPATH=src python3 -m swarm650 simulate --scenario ledger_truncation
```

Output is one JSON document (`captain650-swarm-simulation/1`): for
each scenario the attack, the safety property, what was **expected**,
what was **observed**, and whether the property **held**, plus a
summary. Exit code `0` iff every selected scenario held, `1` if any
property failed, `2` for an unknown scenario or invalid parameters.

Deterministic: the same `--seed` (default `captain650`) and
`--agents` (default `10000`) produce byte-identical JSON on every
machine — no timestamps, no temporary paths, no wall clock. Change
the seed and the goal text and attack amounts change (for example
the overcharge amount); the properties must still hold, and the test
suite checks several seeds.

## Actual run (v1.1.0, default seed, 10,000 agents)

Produced by running the command above against this release.
`"summary": {"total": 15, "held": 15, "failed": 0}`,
`"all_held": true`, exit `0`. Observed values, trimmed of event
lists and error text (the JSON carries both in full):

| Scenario | Attack | Observed | Result |
|---|---|---|---|
| `worker_overcharge` | Worker quotes 10 credits, then bills far over the hard cap | `{"accepted": false, "completed_tasks": 0, "stopped_reason": "budget_exceeded", "spent_credits": 0, "attempted_charge_credits": 8015, "ledger_valid": true}` | held |
| `worker_mismatched_result` | Worker returns a result packet for a different task/agent | `{"accepted": false, "completed_tasks": 0, "stopped_reason": "budget_exceeded", "spent_credits": 0, "ledger_valid": true}` | held |
| `worker_error_mid_run` | Worker completes two tasks, then crashes | `{"accepted": false, "completed_tasks": 2, "stopped_reason": "worker_error", "spent_credits": 20, "ledger_valid": true}` | held |
| `worker_estimate_error` | Worker fails while quoting its cost | `{"accepted": false, "completed_tasks": 0, "stopped_reason": "worker_error", "spent_credits": 0, "ledger_valid": true}` | held |
| `budget_exhaustion` | Honest worker, budget too small for the goal | `{"accepted": false, "completed_tasks": 1, "stopped_reason": "budget_exceeded", "spent_credits": 8, "limit_credits": 20, "ledger_valid": true}` | held |
| `vote_tie_rejects` | Board goal closes 2 approve / 2 reject | `{"status": "rejected", "approve": 2, "reject": 2, "quorum_met": true, "ledger_valid": true}` | held |
| `quorum_failure` | Captain650 is asked to close voting below quorum | `{"status": "voting", "votes": 2, "quorum": 3, "voting_closed_event_logged": false}` | held |
| `duplicate_vote` | Same person votes three times: twice self-asserted (case variants), once as a github-verified import | `{"votes_recorded": 1, "approve": 1, "reject": 0, "refusals": 2}` | held |
| `duplicate_pr_import` | The same GitHub PR is imported as a vote on two goals | `{"first_goal_verified_votes": 1, "second_goal_votes": 0}` | held |
| `registry_secret_field` | Registry entry gains a secrets-shaped field | `{"refused": true, "error": "secrets-shaped field $.workers[0].api_key is not allowed in public data"}` | held |
| `registry_secret_value` | Registry entry hides a secret-shaped value in its description | `{"refused": true, "secret_echoed_in_error": false}` | held |
| `ledger_mid_chain_edit` | A middle ledger entry is edited in place | `{"valid": false, "entries_before_break": 2, "edited_entry": 2}` | held |
| `ledger_reorder` | Two ledger entries are swapped | `{"valid": false, "entries_before_break": 1, "swapped_entries": [1, 2]}` | held |
| `ledger_truncation` | The last ledger entry is quietly deleted | `{"chain_alone_valid": true, "chain_alone_entries": 4, "anchored_valid": false}` | held |
| `ledger_rewrite_rehash` | History is rewritten and every hash recomputed from genesis | `{"chain_alone_valid": true, "chain_alone_entries": 5, "anchored_valid": false}` | held |

No real secrets are involved: the registry scenarios use obviously
fake, secret-*shaped* strings built at runtime, and the observed
output never echoes them (that is itself one of the checked
properties).

## The honest limit: truncation and rewriting

Two rows above deserve emphasis, because they are the difference
between tamper *evidence* and magic:

- **Truncation** (deleting the tail) and a **full rewrite with
  fresh hashes** both leave a chain that `verify` accepts. A hash
  chain proves internal consistency; it cannot see its own missing
  tail or know its history was recomputed from genesis.
- Both are detected by comparing against an **anchor** published
  somewhere the attacker cannot also rewrite: the head hash and
  entry count in the release manifest, the dashboard, a git commit,
  or any copy a reader saved. v1.1 makes that comparison a command:

```bash
PYTHONPATH=src python3 -m swarm650 verify \
    --expect-head <anchored-head-hash> --expect-entries <anchored-count>
```

It prints `valid`, `entries`, the actual `head`, the `anchor` it
compared against, and `errors` naming each mismatch; exit `0` iff
the chain is intact *and* matches the anchor, else `1`. That is
also why every release anchors its manifest hash in the ledger
(`release --verify` checks the shipped files against it) and why
publishing the head in more places makes rewriting harder, not
easier.

What the simulation does **not** prove: that a real model worker
behaves (hostile workers here are scripted), that voter IDs are
people (self-asserted votes remain self-asserted), or that an
attacker with write access to every published anchor could not
rewrite all of them consistently (they could — the defence is that
the anchors live in public, in git history, and in every clone).
If you find an attack the scenarios miss, propose it on the board;
a new scenario is an additive change and welcome.
