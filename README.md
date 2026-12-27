# Captain650 Swarm

**An open-source, fully transparent operating system for 10,000 AI agents.**

Captain650 is the boss/orchestrator. It receives a goal, breaks it into tasks,
assigns specialist agents, records every decision in a public hash-chained
ledger, and lets anyone audit what happened and why.

> Honest scope: this repository can *register, coordinate and simulate*
> 10,000 lightweight agents. It does not pretend that 10,000 large language
> models are running at the same time. Real model-backed workers can plug in
> through the same task/ledger interface, in batches, with budget and safety caps.

## Why

Most multi-agent demos are black boxes. Captain650 Swarm is the opposite:

- **Open source** — MIT licensed, no hidden core.
- **Full transparency** — goals, assignments, votes and results go into an
  append-only, hash-chained public ledger (`transparency/ledger.jsonl`).
- **One accountable boss** — Captain650 assigns work and owns the final call;
  agents propose, review and vote, they do not silently act.
- **Reproducible** — the 10,000-agent roster is generated deterministically
  from a seed. Anyone can regenerate and verify it.
- **Zero dependencies** — Python 3.11+ standard library only.

## Quick start

```bash
PYTHONPATH=src python3 -m swarm650 demo --agents 10000 --goal "Design a public AI research lab"
PYTHONPATH=src python3 -m swarm650 verify --ledger transparency/ledger.jsonl
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Architecture

```
                 ┌────────────────────┐
   Goal ───────► │  Captain650 (boss) │
                 └─────────┬──────────┘
                           │ decomposes + assigns
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
   100 squads        10 roles each      reviewers/auditors
   × 100 agents      (research, build,  (vote, veto unsafe
   = 10,000 agents    test, document…)   or unverified work)
        └──────────────────┼──────────────────┘
                           ▼
              Public transparency ledger
              (hash-chained, append-only)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
[TRANSPARENCY.md](TRANSPARENCY.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

## Status

v0.2 — deterministic roster, orchestrator, ledger, CLI, tests, and a public
web dashboard (`docs/index.html`, regenerate with `python3 -m swarm650 dashboard`).
Next: model-backed worker adapters and signed releases.
