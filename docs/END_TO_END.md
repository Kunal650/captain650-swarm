# End to end: propose → vote → close → dispatch → reputation → export

One runnable example that touches every part of the swarm, in a
throwaway directory, with deterministic output:

```bash
git clone https://github.com/Kunal650/captain650-swarm
cd captain650-swarm
PYTHONPATH=src python3 examples/end_to_end.py
```

No dependencies, no model, no network, no API keys. The example
creates a temporary board and ledger, runs the whole flow against
them, and deletes them afterwards — the real `board/tasks.json`
and `transparency/ledger.jsonl` are never touched, and the three
votes below are example IDs on that throwaway board, not real
votes. The worker is the registry's deterministic `mock`, so the
output is identical on every run and every machine.

## What happens, step by step

1. **Propose** — a goal ("Write a research brief on public AI
   transparency") goes on the board. Its ID is deterministic:
   a hash of proposer + title. A `board_goal_proposed` event lands
   in the ledger.
2. **Vote** — three example voters approve (self-asserted IDs;
   quorum is 3). Each vote is a `board_vote_cast` event with the
   running tally, verified and self-asserted counted separately.
3. **Close** — Captain650 closes voting. Approvals strictly
   exceed rejections, so the goal is `accepted`
   (`board_voting_closed`, then a status change).
4. **Select a worker** — `mock` is selected from the public
   registry (`registry/workers.json`) under a 100-credit budget.
   Selection respects the budget cap and endpoint policy; a
   listing grants no trust and loads no code.
5. **Dispatch** — Captain650 runs the accepted goal as the
   `research-brief` task template through that worker, under the
   hard cap. The ledger records `board_dispatched`, then
   `template_instantiated` (template ID, version, SHA-256, goal,
   budget, acceptance criteria) *before* the run starts, then
   `worker_run_started`, a hashed task/result packet pair per
   task, and the `decision`. All 5 tasks complete for 69 of 100
   credits; reviewers/auditors who did no work approve 78 of 101;
   the result is linked back onto the board and the goal is
   `done`. The mock worker is a dry-run: it does not evaluate the
   template's acceptance criteria, and the docs say so.
6. **Reputation** — the five workers now have earned reputation,
   replayed from the throwaway ledger alone: 5 agents with track
   records, top earned score 92 (one accepted result each).
7. **Verify + export** — the hash chain verifies (24 entries),
   and the public state exports as `export.json` plus five CSV
   tables, scanned for secrets-shaped fields before writing.

The same flow is available from the CLI against the real board —
`board propose`, `board vote`, `board close`, then
`board dispatch --id G-… --template research-brief
--registry-worker mock` — see [docs/API.md](API.md). Outsiders do
it by pull request with the changed board and ledger together
([GOVERNANCE.md](../GOVERNANCE.md)).

## Expected output (exact)

Produced by running the command above against v1.0.0; your output
should match byte-for-byte.

```
1. proposed G-b7ffbbf1d0 status=proposed
2. votes approve=3 reject=0 quorum_met=True
3. voting closed status=accepted
4. registry selected worker=mock constructible=True
5. dispatched template=research-brief tasks=5/5 spent=69/100 credits accepted=True status=done
6. reputation agents_with_track_record=5 top_earned_score=92
7. ledger valid=True entries=24 export_files=6 board_goals=1
{
  "agents_with_track_record": 5,
  "budget_credits": 100,
  "completed_tasks": 5,
  "export_files": [
    "board_goals.csv",
    "export.json",
    "ledger_events.csv",
    "reputation_leaders.csv",
    "roster_roles.csv",
    "roster_squads.csv"
  ],
  "goal_id": "G-b7ffbbf1d0",
  "ledger_entries": 24,
  "ledger_valid": true,
  "planned_tasks": 5,
  "reviewer_approvals": 78,
  "reviewer_voters": 101,
  "spent_credits": 69,
  "status": "done",
  "template": "research-brief",
  "worker": "mock"
}
```

To audit the real thing instead of the throwaway example, run
[docs/AUDIT.md](AUDIT.md).
