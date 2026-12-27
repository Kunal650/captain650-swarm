---
name: Goal proposal
about: Propose a goal for the swarm (the board is the source of truth)
title: "[goal] "
labels: goal
---

Goals live on the community task board (`board/tasks.json`), where
they collect public votes. This issue is for discussing a goal before
or alongside proposing it.

## Goal

<!-- One sentence. Board titles are 3-120 characters; duplicates of
     open goals are rejected, so check `board list` first. -->

## Why

<!-- What improves, and how anyone can verify it shipped. -->

## Proposed on the board?

- [ ] Yes — goal ID: `G-...` (PR that added it: #...)
- [ ] Not yet — propose with:
      `PYTHONPATH=src python3 -m swarm650 board propose --title "..." --proposer your-name`
      then open a PR with the changed `board/tasks.json` and
      `transparency/ledger.jsonl` together.

## Voting

Vote in a PR so it can be imported as github-verified (see
GOVERNANCE.md), or cast a self-asserted vote with `board vote`.
Quorum is 3; Captain650 closes voting and dispatches accepted goals.
