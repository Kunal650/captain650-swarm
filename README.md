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
PYTHONPATH=src python3 -m swarm650 work --goal "Design a public AI research lab" --budget 100
PYTHONPATH=src python3 -m swarm650 verify --ledger transparency/ledger.jsonl
PYTHONPATH=src python3 -m swarm650 release --verify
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

v0.4 — deterministic roster, orchestrator, ledger, CLI, tests, a public web
dashboard (`docs/index.html`, regenerate with `python3 -m swarm650 dashboard`),
model-backed worker adapters with hard budget caps, and signed releases with
reproducible builds. See [CHANGELOG.md](CHANGELOG.md).

## Workers and budget caps (v0.3)

`python3 -m swarm650 work --goal "..." --budget 100` runs a goal through
worker adapters. Each worker receives a task packet (goal, role, constraints,
budget, deadline) and returns a result packet (output, evidence, cost); both
packets are hashed into the transparency ledger. The budget and worker are
logged before the run starts, every task's estimated cost is checked against
the remaining cap *before* it runs, and a run that would exceed its budget
stops and logs a `budget_exceeded` event instead of spending. Acceptance
still needs a reviewer/auditor vote, with the workers excluded — builders
cannot approve their own work.

The built-in `mock` worker is a deterministic dry-run: no model, no API keys,
no network, so demos and tests run anywhere. Real providers plug in as
adapters (`CallableWorkerAdapter` in `src/swarm650/workers.py`, see
`examples/worker_demo.py`); they are never required, and a worker only ever
receives its task packet — credentials stay inside the operator's adapter
and never enter a packet or the ledger.

## Signed releases and reproducible builds (v0.4)

`python3 -m swarm650 release` writes `transparency/release-manifest.json`:
canonical JSON listing the SHA-256 of every shipped file, the version, the
ledger head hash and entry count, and the test count — recomputable
byte-for-byte by anyone, and identical if generated twice. The manifest's
own SHA-256 is anchored in the hash-chained transparency ledger as a
`release` event. `python3 -m swarm650 release --verify` fails loudly if any
shipped file changed, went missing, or was added after the release.

Honest scope: this "signature" is tamper evidence, not a cryptographic
identity claim — there is no private key yet. A real signing key would sign
that same manifest hash later, without changing the format; the details and
the plug-in point are documented in `src/swarm650/release.py`.

Next: community task board — public goals, public votes.
