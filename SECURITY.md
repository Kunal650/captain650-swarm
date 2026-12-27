# Security Policy

## Reporting a vulnerability

Please do **not** open a public issue with exploit details.

Use GitHub's private vulnerability reporting for this repository
(the **Security** tab → **Report a vulnerability** on
`Kunal650/captain650-swarm`). If that option is unavailable, open a
minimal public issue saying only that you have a security report and
how maintainers can reach you — no details — and a maintainer will
open a private channel.

Include what you can: affected version/commit, a reproduction, and
the impact you believe it has. We will acknowledge the report,
investigate in the open where possible, and credit reporters who
want credit once a fix ships.

## What counts

Captain650 Swarm is a zero-dependency Python project with a public
ledger. Especially in scope:

- Anything that lets someone forge or rewrite ledger history,
  board votes (including verified-vote imports), release manifests,
  or reputation scores without detection.
- Budget-cap bypasses: a worker run spending past its cap, or a
  result being accepted without the reviewer/auditor vote.
- Credential or private-data leakage into packets, the ledger, the
  dashboard, or a local-model endpoint the operator did not choose.
- Code execution or path traversal via board files, PR records, or
  other untrusted JSON input.

Out of scope: the documented honest limits (self-asserted voter IDs
are not identity; the release anchor is tamper evidence, not an
identity signature; 10,000 lightweight agents are not 10,000 large
models). If a claim in the docs is stronger than the code, that is a
bug — report it as one.

## Ground rules

- Never commit secrets or private data. The ledger is public by
  design; see [TRANSPARENCY.md](TRANSPARENCY.md).
- Test against your own clone and throwaway ledgers
  (`--ledger /tmp/...`), never against other people's systems.
- Fixes land as ordinary pull requests with tests, and the release
  manifest is regenerated so `release --verify` stays green.
