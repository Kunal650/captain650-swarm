# Performance: scale proof, not adjectives

Captain650 Swarm claims to register and coordinate 10,000 agents.
Since v0.8 that claim ships with its own measuring instrument:

```bash
PYTHONPATH=src python3 -m swarm650 benchmark
```

It prints machine-readable JSON. The *work* is deterministic —
counts, the roster hash, and credits spent are identical on every
run, on every machine. The *timings* are wall clock and will vary
with your CPU, Python version, and whatever else your machine is
doing. No model, network, or API key is involved, and benchmarking
never writes to the public ledger.

## What is measured

1. **Roster generation** — all 10,000 agents (100 squads × 100, 10
   roles) generated from the seed, plus the SHA-256 of the whole
   roster (the same hash `docs/AUDIT.md` checks).
2. **Ledger verification** — the public transparency ledger, and a
   synthetic 1,000-entry hash-chained ledger built in a temporary
   directory (build time excluded, deleted afterwards), so
   throughput is measured on more than a handful of entries. Every
   entry's hash and predecessor link are recomputed.
3. **Worker dispatch** — 1,000 tasks through the deterministic mock
   worker under a hard budget cap (15,000 credits; mock costs are
   5–15 per task, so the cap always fits and completion proves
   throughput, not budget luck). Each task packet and result packet
   is hashed and appended to a throwaway hash-chained ledger,
   exactly as the orchestrator does for a real run — 2,002 ledger
   entries written, then deleted. This is the coordination cost:
   packet hashing, budget accounting, and ledger appends. It is
   *not* model inference time; a real model worker's latency would
   dominate and is the operator's to measure with their adapter.
4. **Reputation replay** — earned scores recomputed from ledger
   history and applied to the full 10,000-agent roster, for both
   the public ledger and the 1,000-outcome dispatch ledger above.

Parameters are adjustable (`--agents`, `--tasks`,
`--ledger-entries`, `--ledger`); invalid values fail loudly with
exit 2. The test suite checks structure, counts, and determinism
of the work — never timing thresholds, which would be flaky and
machine-specific.

## Example run

One actual run, **2026-12-27**, on the machine that built v0.8.0
(Linux x86_64, 4 CPUs visible, Python 3.12.3). At that moment the
public ledger had 47 entries; it grows with every release, so your
entry count will be higher and your timings will differ. The
deterministic fields — roster hash, 1,000/1,000 tasks, 9,915 of
15,000 credits spent — should match exactly.

```json
{
  "format": "captain650-swarm-benchmark/1",
  "version": "0.8.0",
  "machine": {
    "python": "3.12.3",
    "system": "Linux",
    "machine": "x86_64",
    "cpu_count": 4
  },
  "parameters": {
    "agents": 10000,
    "tasks": 1000,
    "ledger_entries": 1000,
    "ledger": "transparency/ledger.jsonl"
  },
  "benchmarks": [
    {
      "name": "roster_generation",
      "agents": 10000,
      "squads": 100,
      "roles": 10,
      "roster_sha256": "f5056ed9270e2eb7421b39dd44407525799d66be30bab3b6e3c661af9046496c",
      "seconds": 0.029171,
      "agents_per_second": 342810.0
    },
    {
      "name": "ledger_verification",
      "public_ledger": {
        "path": "transparency/ledger.jsonl",
        "exists": true,
        "valid": true,
        "entries": 47,
        "seconds": 0.00108,
        "entries_per_second": 43504.5
      },
      "synthetic_ledger": {
        "entries": 1000,
        "valid": true,
        "seconds": 0.009612,
        "entries_per_second": 104036.4,
        "note": "synthetic hash-chained ledger built in a temp directory for this measurement, then deleted; build time is not included"
      }
    },
    {
      "name": "worker_dispatch",
      "worker": "mock",
      "planned_tasks": 1000,
      "completed_tasks": 1000,
      "budget_credits": 15000,
      "spent_credits": 9915,
      "ledger_entries_written": 2002,
      "seconds": 0.147107,
      "tasks_per_second": 6797.8,
      "note": "deterministic mock worker (no model, no network); task/result packets hashed and appended to a throwaway hash-chained ledger, then deleted"
    },
    {
      "name": "reputation_replay",
      "agents": 10000,
      "public_ledger": {
        "entries": 47,
        "agents_with_track_record": 8,
        "seconds": 0.000842
      },
      "dispatch_ledger": {
        "entries": 2002,
        "agents_with_track_record": 1000,
        "seconds": 0.007907,
        "entries_per_second": 253187.2,
        "note": "the synthetic dispatch ledger above: earned scores recomputed and applied to the full roster"
      }
    }
  ],
  "note": "Work is deterministic (counts, roster hash and credits spent are identical every run); seconds are this machine's wall clock and will vary. No model, network or API key is involved, and the public ledger is never written to."
}
```

Headline reading of that one run: the full roster regenerates in
~0.03 s, a 1,000-entry ledger verifies in ~0.01 s (~104k
entries/s), 1,000 budget-capped tasks dispatch with full packet
hashing and ledger appends in ~0.15 s (~6.8k tasks/s), and
reputation replay over 2,002 entries applied to 10,000 agents
takes ~0.008 s. Coordination is cheap; model calls are the
expensive part, which is exactly why they are batched and capped.

## Public data exports

```bash
PYTHONPATH=src python3 -m swarm650 export --out /tmp/swarm650-export
```

Writes `export.json` (roster summary with squads, roles and
reputation leaders; board state with verified/self-asserted
tallies; ledger summary with head hash and per-event counts) plus
`roster_squads.csv`, `roster_roles.csv`,
`reputation_leaders.csv`, `board_goals.csv`, and
`ledger_events.csv`. Ordering is deterministic — same state,
identical bytes — and the whole structure is scanned for
secrets-shaped field names before anything is written; the export
refuses rather than leak. Export outside the repo (as above):
generated exports are not shipped files, and leaving them in the
tree will correctly make `release --verify` fail.
