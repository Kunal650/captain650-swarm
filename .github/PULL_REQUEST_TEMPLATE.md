## What this changes

<!-- One or two sentences. Link the board goal if there is one: G-... -->

## Checklist

- [ ] Tests pass: `PYTHONPATH=src python3 -m unittest discover -s tests -v`
- [ ] Behaviour changes have tests; the core stays dependency-free
      (Python 3.11+ standard library only) unless this PR explains why not
- [ ] No secrets or private data anywhere — the ledger is public by design
- [ ] Docs updated where behaviour changed (README / docs / TRANSPARENCY.md)

## Board votes and proposals (delete if not applicable)

- [ ] `board/tasks.json` and `transparency/ledger.jsonl` changed
      together (a board change without its ledger events won't merge)
- [ ] For a vote: this PR's description states `Vote: G-... approve|reject`
      so a maintainer can import it as github-verified (GOVERNANCE.md)
- [ ] `PYTHONPATH=src python3 -m swarm650 verify` passes on the ledger

## Releases (maintainers)

- [ ] Dashboard regenerated if board/ledger/reputation changed
- [ ] `python3 -m swarm650 release` run and `release --verify` green
