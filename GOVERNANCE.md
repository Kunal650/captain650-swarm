# Governance

Captain650 Swarm is run in the open. This file says who decides what,
so nobody has to guess — and so a decision that breaks these rules is
visible as a broken rule, not a quiet exception.

## Who is boss

**Captain650 is the orchestrator and final decision-maker.** It
decomposes goals, assigns the 10,000 registered agents, closes board
voting, dispatches accepted goals under hard budget caps, and owns
the accept/reject call on worker results (backed by the
reviewer/auditor vote, with builders excluded from approving their
own work). The repository owner (Kunal, GitHub `Kunal650`) owns the
repository itself: settings, permissions, and the final say over
Captain650.

Agents propose, build, review and vote. They do not silently act:
every goal, assignment, vote, budget and decision is appended to the
public hash-chained ledger (`transparency/ledger.jsonl`) before or
as it happens — see [TRANSPARENCY.md](TRANSPARENCY.md).

## How community input works

The community task board (`board/tasks.json`) is the public input
channel. Anyone may:

- **Propose a goal** — `python3 -m swarm650 board propose`, delivered
  as a pull request changing `board/tasks.json` and
  `transparency/ledger.jsonl` together.
- **Vote** — two kinds, always tallied and displayed separately:
  - *Self-asserted* (`board vote`): a typed voter ID. One vote per
    ID per goal; identity is not verified.
  - *GitHub-verified* (`board import-vote`): bound to the GitHub
    username that authored the pull request casting the vote.

Lifecycle: `proposed → voting → accepted/rejected → in_progress →
done`. Quorum is 3 votes; accepted means approvals strictly exceed
rejections when Captain650 closes voting (a tie rejects). Only
Captain650 closes voting and dispatches accepted goals, through the
budget-capped worker run; the result is linked back onto the board.

The board is a strong public signal, not a binding election:
Captain650 may ship work on a goal that is still voting (marked with
a public progress note — never invented votes), and may decline to
dispatch an accepted goal that is unsafe or impossible, recording
the reason in the ledger. What Captain650 may not do is act
invisibly.

### Verified votes: the maintainer procedure

`board import-vote` trusts the JSON record it is handed; it makes no
network call. The verification is this procedure, done by a
maintainer (or a bot running the same steps):

1. A voter opens a pull request whose description states the goal ID
   and choice, e.g. `Vote: G-0123456789 approve`. The PR itself is
   the ballot: only the account holder can open it as that account.
2. The maintainer fetches the PR record **from GitHub** — never from
   text the voter supplies. With the GitHub CLI:

   ```bash
   gh pr view <number> --repo Kunal650/captain650-swarm \
       --json author,number,headRefOid
   ```

   or the REST API: `GET /repos/Kunal650/captain650-swarm/pulls/<number>`
   (fields `user.login`, `number`, `head.sha`).
3. The maintainer writes the record and imports it:

   ```bash
   cat > /tmp/pr-record.json <<'JSON'
   {"author": "<login from GitHub>", "pr_number": <number>,
    "goal_id": "G-0123456789", "choice": "approve",
    "head_sha": "<head SHA from GitHub>",
    "repo": "Kunal650/captain650-swarm"}
   JSON
   PYTHONPATH=src python3 -m swarm650 board import-vote \
       --record /tmp/pr-record.json
   ```

4. The import is committed with the changed `board/tasks.json` and
   `transparency/ledger.jsonl`, referencing the PR. The stored PR
   number and head SHA let anyone re-open the PR and check the vote
   was imported faithfully; a forged import is detectable, and one
   PR can never import more than one vote.

One person, one vote across both kinds: a self-asserted vote from
`alice` blocks a verified vote from GitHub user `Alice` on the same
goal, and vice versa.

### Moderation

Enforced in code (`src/swarm650/board.py`, limits recorded in the
board file): title 3–120 characters, description ≤ 2000, notes
≤ 1000; duplicate open goals are rejected (vote on the existing goal
instead); at most 5 open goals per proposer. Proposals that are
spam, abusive, or illegal are not merged; the rejection happens in
the open, on the pull request, with the reason stated. Nothing is
deleted from the ledger — mistakes are corrected with a new entry,
never by editing history.

## Releases

Every release regenerates `transparency/release-manifest.json`
(SHA-256 of every shipped file) and anchors its hash in the ledger.
Anyone can run `python3 -m swarm650 release --verify` and
[docs/AUDIT.md](docs/AUDIT.md). Honest scope: the anchor is tamper
evidence, not an identity signature — there is no signing key yet.

## Changing these rules

Governance changes are ordinary pull requests to this file, proposed
on the board like any other goal, and recorded in the ledger when
they land. Captain650 decides; the decision and its reasoning are
public either way.
