# Transparency Charter

1. Every goal, task assignment, vote, result and Captain650 decision is
   written to `transparency/ledger.jsonl`.
2. Ledger entries are hash-chained: changing an old entry breaks verification.
3. No secrets, credentials, private user data or raw private prompts are ever
   written to the public ledger. Only public task summaries belong there.
4. Agent identities are deterministic and public. No hidden agents.
5. Budgets, model choices and worker counts for a run must be logged before
   the run starts, not reconstructed afterwards.
6. Anyone may run `python3 -m swarm650 verify` and audit the chain.
7. Mistakes are corrected with a new ledger entry, never by editing history.
8. Every release is anchored in the ledger: the release manifest's
   SHA-256 is recorded in a `release` event, and anyone may run
   `python3 -m swarm650 release --verify` to check that the shipped
   files still match it exactly.
9. The community board is public data (`board/tasks.json`): every
   proposal, vote, status change, progress note and dispatch result
   is also a ledger event. Votes are labelled by kind wherever
   tallies are shown: self-asserted IDs prove a vote was recorded,
   not who the voter is; github-verified votes (v0.7) carry the PR
   number and head SHA in the board and the ledger so anyone can
   re-check the PR they were imported from. Shipped work on a goal
   that has not met quorum is marked with a progress note, never
   with invented votes or a quiet status change.
10. Agent reputation is public and replayable: seeded scores are
    deterministic, and earned scores are computed from ledger
    outcomes by the formula in `src/swarm650/reputation.py`. Anyone
    may run `python3 -m swarm650 reputation` and recompute them.
11. A local-model worker sends only the task prompt, only to the
    endpoint the operator configured (loopback by default). Worker
    failures are ledger events (`worker_error`), not silent retries.
12. Moderation is code, not vibes: board length limits, duplicate
    rejection and the per-proposer open-goal limit are enforced in
    `src/swarm650/board.py` and recorded in the board file's rules.
    Governance, security reporting and conduct rules are public
    (GOVERNANCE.md, SECURITY.md, CODE_OF_CONDUCT.md).
13. Scale claims ship with their measuring instrument:
    `python3 -m swarm650 benchmark` reproduces the roster, ledger,
    dispatch and reputation numbers on your machine (deterministic
    work, honest wall-clock timings; docs/PERFORMANCE.md). Public
    data exports (`python3 -m swarm650 export`) are deterministic
    JSON + CSV of roster, board and ledger state, scanned for
    secrets-shaped field names before writing — the export refuses
    rather than leak.
14. The worker registry (`registry/workers.json`) and task
    templates (`templates/tasks.json`) are public data, reviewed
    like everything else. A registry entry describes a worker; it
    grants no trust, loads no code, and validation rejects
    secrets-shaped field names and values so it can never carry a
    credential. Selection respects the budget cap and loopback
    policy, and both are enforced again at run time. Running a
    template records a `template_instantiated` event (template ID,
    version, hash, goal, budget, worker, acceptance criteria)
    before the run starts; merely instantiating one records
    nothing and says so.
15. The public API is a contract (v1.0): docs/API.md lists every
    CLI command, exit code, and JSON format, with a 1.x stability
    promise and deprecation policy. What is live and what is not
    is stated as plainly either way — docs/FAQ.md and
    docs/PAGES.md record that GitHub Pages is live at
    kunal650.github.io/captain650-swarm and CI is running on
    GitHub (both since 2026-12-27), with live run status left to
    the Actions page. Examples that
    demonstrate the flow (examples/end_to_end.py) run against
    throwaway boards and ledgers and say so; example votes are
    never real votes.
16. Safety claims ship with their attacker (v1.1):
    `python3 -m swarm650 simulate` runs fifteen deterministic
    adversarial scenarios (overcharging/crashing workers, budget
    exhaustion, tied/below-quorum/duplicate votes, registry secret
    injection, ledger edit/reorder/truncation/rewrite) against
    throwaway state and reports expected vs observed; the public
    board and ledger are never touched. The honest limit is stated
    in the output: truncation and a full rewrite with fresh hashes
    are invisible to the chain alone and are detected only against
    an anchored head hash / entry count
    (`verify --expect-head/--expect-entries`, the release
    manifest). Docs: docs/SIMULATION.md.
17. Money is public too (v1.2): the offer catalogue
    (`commerce/offers.json`) and the revenue ledger
    (`commerce/revenue-ledger.json`) are public data, and the
    revenue ledger starts at zero — zero orders, zero revenue,
    no fake sales, customers, or testimonials. Revenue is
    claimed only when an order is recorded; quoted and cancelled
    orders never count, refunds subtract in the open. Customers
    appear only as a salted SHA-256 hash: names, emails and other
    personal data are rejected by the tooling, as are secrets.
    A quote (`commerce quote`) is a deterministic,
    hash-verifiable document, not a charge — no payment is
    processed here, no card data is collected, and taxes/fees
    are stated as not included rather than invented. A `paid`
    order is recorded by the maintainer only after verifying the
    receipt outside the repo (docs/EARNING.md), at the public
    catalogue amount, against a recomputable quote hash.
18. Audits audit themselves first (v1.3): the sample report
    (`docs/SAMPLE_AUDIT.md`, `docs/sample-audit.json`,
    `python3 -m swarm650 audit`) runs the paid-audit methodology
    on this repo's own public artifacts and publishes the
    result with known gaps named — no identity signing key,
    self-asserted seeded votes (CI and Pages closed as pass
    findings in v1.6.0, live status maintainer-reported). No
    client is invented, revenue
    is stated as the order book states it (zero so far), and
    the report is deterministic and hash-verifiable. Outreach
    drafts (`docs/OUTREACH.md`) follow the same rules: no fake
    metrics, no guaranteed income, permission-based contact
    only, and nothing is posted or sent without the repo
    owner's decision.
19. The landing page claims only what the repo backs up
    (v1.4): `docs/index.html` is generated deterministically
    from the same public files the CLI reads — offers/pricing,
    public revenue (zero rendered as zero), the sample-audit
    verdict with its known gaps, board tallies, ledger status —
    and its hero states plainly that the 10,000 agents are
    deterministic lightweight agents, not LLMs. The page needs
    no JavaScript and loads no external assets, fonts or
    trackers; the only absolute URLs are github.com/Kunal650
    links plus the page's own kunal650.github.io address,
    enforced by tests. GitHub Pages is live at
    kunal650.github.io/captain650-swarm and CI is running on
    GitHub; docs/PAGES.md records how both were enabled. The
    sister project, Captain650 Janata, is
    cross-linked as what it is: a separate repo with its own
    ledger and revenue book — no shared numbers.
20. Intake asks for scoping facts, never for trust (v1.5): the
    client intake kit (`python3 -m swarm650 intake
    template|validate`, the audit/work-pack issue template) has
    no field for a name, email, credential, or customer data,
    and validation rejects secrets-shaped and PII-shaped fields
    and values in code. Validation is local and read-only —
    nothing is recorded, no network call is made — and the
    deterministic summary's suggested offer is stated with its
    reasons, never presented as a quote or a promise. The
    delivery runbook (docs/RUNBOOK.md) publishes the whole
    inquiry-to-refund procedure with exact commands: scope
    confirmed in writing, quote hash recomputable, payment
    verified by the maintainer from the provider/bank record
    (never a customer screenshot), order recorded at the
    catalogue amount with the customer as a salted hash,
    refunds recorded the same day. What is never promised is
    written down too.
21. Live claims carry their evidence (v1.6): GitHub Pages is
    live at kunal650.github.io/captain650-swarm, CI runs on
    GitHub (workflow added via the web UI, run #1 started
    2026-12-27), the launch announcement is issue #1, and a
    daily issue watch checks for free-scan and paid requests.
    The sample audit's CI/Pages findings flipped from known gaps
    to pass with the honest limit in the finding itself: the
    tool makes no network call, so live status is
    maintainer-reported and the Actions/Pages URLs are the
    checkable evidence. The workflow file is hashed in the
    release manifest since v1.6.0. Remaining known gaps — no
    identity signing key, self-asserted seeded votes — stay
    named. Revenue is still zero until the order book says
    otherwise.
22. The free scan respects the client's repo (v1.7):
    `audit --target DIR` is read-only and offline, executes no
    target code, follows no symlinks (nothing outside the
    target can be read), skips `.git`/`node_modules`/
    virtualenvs, caps what it reads and says when caps were
    hit, and reports secret-shaped strings by `file:line` and
    pattern kind only — the value is never copied into the
    report, so a scan report is safe to share back. Findings
    are observations (a budget mention is not a hard cap),
    `fail` is reserved for secret-shaped strings or a
    committed `.env`, and the scan is advisory, not a security
    certification.
23. Scan deliverables do not overclaim (v1.8): the HTML report
    is a standalone file (inline CSS, no JavaScript, no external
    assets or trackers) with every target-derived string escaped,
    so a hostile path in a scanned tree cannot inject markup; the
    SVG badge states only "transparency scan: <verdict>" with
    pass/gap/fail counts — never "certified" or "secure" — and is
    a snapshot the owner regenerates; the SARIF export carries
    non-pass findings with locations and no secret values (none
    exist in the report to carry).
