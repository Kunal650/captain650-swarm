# Sample Agent Audit — Captain650 Swarm (self-audit)

> **Sample report, clearly labelled.** This is Captain650 auditing
> its own public artifacts with the Free Transparency Scan /
> Agent Audit Starter methodology ([commerce/offers.json](../commerce/offers.json),
> [docs/EARNING.md](EARNING.md)). No client is involved or invented,
> revenue is whatever the public order book says (zero so far), and
> this is not a security certification — audits are advisory.
> Regenerate it yourself: `PYTHONPATH=src python3 -m swarm650 audit`
> (JSON) or `... audit --markdown` (this rendering). Machine-readable
> twin: [docs/sample-audit.json](sample-audit.json).

- Subject: Captain650 Swarm (10,000 agents audited)
- Report format: `captain650-swarm-audit-report/1` · version 1.4.0
- Verdict: **pass-with-known-gaps** — 10 pass, 0 fail, 4 known gaps of 14 findings
- Report SHA-256: `1e83712e22f85de7e1a2821a0daf842d35620969a94704ee02f3892a76aefe90` (canonical JSON, hash field excluded; recompute it yourself)

## Methodology

Every check is a runnable command against public artifacts — roster,
ledger, release manifest, budget caps, board votes, reputation,
worker registry, task templates, offers/quotes/revenue, public
exports, and the adversarial simulation. No network calls, no
credentials read, and nothing writes to the public board or ledger:
budget-cap, simulation and export checks run in throwaway state.
Benchmarks are excluded because timings are not deterministic
([docs/PERFORMANCE.md](PERFORMANCE.md) covers them). A finding is
`pass`, `fail`, or `known-gap`: known gaps are real limitations
stated in the open, never hidden inside a pass.

## Findings

| # | Finding | Status | Severity |
|---|---|---|---|
| 1 | Agent roster is deterministic and reproducible (`roster-determinism`) | pass | info |
| 2 | Transparency ledger hash chain is intact (`ledger-chain`) | pass | info |
| 3 | Shipped files match the ledger-anchored release manifest (`release-manifest`) | pass | info |
| 4 | Budget caps are hard and builders cannot approve their own work (`budget-caps`) | pass | info |
| 5 | Board tallies match ledger vote events, one vote per person per goal (`vote-integrity`) | pass | info |
| 6 | Adversarial scenarios fail to break the safety properties (`adversarial-simulation`) | pass | info |
| 7 | Worker registry and task templates validate (secrets scan included) (`registry-and-templates`) | pass | info |
| 8 | Offer catalogue validates, quotes recompute, revenue is public (`offers-quotes-revenue`) | pass | info |
| 9 | Earned reputation replays deterministically from the ledger (`reputation-replay`) | pass | info |
| 10 | Public state exports deterministically and refuses secrets-shaped fields (`public-export`) | pass | info |
| 11 | CI is not running on GitHub (`gap-ci-not-running`) | known-gap | medium |
| 12 | Dashboard has no public GitHub Pages URL (`gap-dashboard-not-published`) | known-gap | low |
| 13 | Release anchor is tamper evidence, not an identity signature (`gap-no-identity-signing-key`) | known-gap | low |
| 14 | Seeded board votes are self-asserted, not verified identity (`gap-self-asserted-votes`) | known-gap | low |

## Evidence and recommendations

### 1. Agent roster is deterministic and reproducible

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 agents --count 10000`
- Observed: `{"agents": 10000, "deterministic": true, "roles": 10, "roster_sha256": "f5056ed9270e2eb7421b39dd44407525799d66be30bab3b6e3c661af9046496c", "squads": 100}`
- Recommendation: None. The roster is a pure function of the seed; regenerate and compare the hash.

### 2. Transparency ledger hash chain is intact

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 verify --ledger transparency/ledger.jsonl`
- Observed: `{"entries": 54, "valid": true}`
- Recommendation: None if valid. If invalid, treat every recorded decision as unproven until the break is explained; corrections are new entries, never edits.

### 3. Shipped files match the ledger-anchored release manifest

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 release --verify`
- Observed: `{"errors": [], "file_count": 70, "manifest_version": "1.4.0", "test_count": 129, "valid": true}`
- Recommendation: None if valid. If invalid, the named files changed after the release anchor; regenerate the release or revert the change, in the open.

### 4. Budget caps are hard and builders cannot approve their own work

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 work --goal "Design a public AI research lab" --budget 20 --ledger /tmp/audit.jsonl (then --budget 100 on a fresh ledger)`
- Observed: `{"full_budget": {"accepted": true, "approvals": 78, "completed_tasks": 8, "limit_credits": 100, "planned_tasks": 8, "spent_credits": 70, "voters": 101}, "small_budget": {"accepted": false, "completed_tasks": 2, "limit_credits": 20, "planned_tasks": 8, "spent_credits": 20, "stopped_reason": "budget_exceeded"}, "workers_excluded_from_voters": true}`
- Recommendation: None if held. A cap that can be exceeded, or workers voting on their own results, breaks the core promise.

### 5. Board tallies match ledger vote events, one vote per person per goal

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 board list`
- Observed: `{"board_events_in_ledger": 15, "by_status": {"voting": 4}, "goals": 4, "mismatches": [], "self_asserted_votes": 4, "verified_votes": 0}`
- Recommendation: None if tallies agree. A mismatch means the board and the ledger tell different stories; trust neither until reconciled in public.

### 6. Adversarial scenarios fail to break the safety properties

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 simulate`
- Observed: `{"all_held": true, "seed": "captain650", "summary": {"failed": 0, "held": 15, "total": 15}}`
- Recommendation: None if all held. Any failed scenario is a live counterexample to a safety claim; fix the code or retract the claim.

### 7. Worker registry and task templates validate (secrets scan included)

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 registry validate && python3 -m swarm650 template list`
- Observed: `{"templates": ["audit-checklist", "code-review", "doc-draft", "research-brief", "test-plan"], "workers": ["local-model", "mock"]}`
- Recommendation: None. A listing grants no trust and loads no code; keep secrets out of both files.

### 8. Offer catalogue validates, quotes recompute, revenue is public

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 commerce offers --validate && python3 -m swarm650 commerce revenue`
- Observed: `{"offers": ["agent-audit-starter", "assurance-retainer", "free-scan", "github-sponsors", "swarm-work-pack", "transparency-audit-pro"], "orders": 0, "revenue": {"INR": {"gross": 0, "net": 0, "refunds": 0}, "USD": {"gross": 0, "net": 0, "refunds": 0}}, "sample_quote": {"currency": "INR", "hash_recomputes": true, "issued_on": "2026-12-27", "offer_id": "agent-audit-starter", "quote_sha256": "6342ed301edac350ee8a9643862b6df594b11d9c7f07cf300b4abedbaf7f3774", "total": 4999}}`
- Recommendation: None if the quote hash recomputes. Revenue is whatever the order book says — zero is reported as zero, never rounded up into a story.

### 9. Earned reputation replays deterministically from the ledger

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 reputation --top 3`
- Observed: `{"agents_with_track_record": 8, "top_earned_score": 92}`
- Recommendation: None. Scores are a pure function of ledger outcomes; there is no hidden reputation database.

### 10. Public state exports deterministically and refuses secrets-shaped fields

- Status: **pass** · severity info
- Evidence: `python3 -m swarm650 export --out /tmp/swarm650-export`
- Observed: `{"board_goals": 4, "files": ["board_goals.csv", "export.json", "ledger_events.csv", "reputation_leaders.csv", "roster_roles.csv", "roster_squads.csv"], "ledger_entries": 54, "ledger_valid": true}`
- Recommendation: None if valid. Export twice and diff: identical bytes or it is not deterministic.

### 11. CI is not running on GitHub

- Status: **known-gap** · severity medium
- Evidence: `docs/FAQ.md (Is the dashboard live on GitHub Pages? Is CI running?)`
- Observed: `{"note": "The audit makes no network call. Project docs (docs/FAQ.md) state the workflow file cannot be pushed with the current GitHub App permissions (no workflows permission), so no CI runs on GitHub and the file is excluded from the manifest.", "workflow_file_present_locally": true, "workflow_in_release_manifest": false}`
- Recommendation: Repo owner: grant workflows permission or add .github/workflows/ci.yml manually, then include it in the release manifest. Until then, tests are run locally and the count is anchored in the manifest.

### 12. Dashboard has no public GitHub Pages URL

- Status: **known-gap** · severity low
- Evidence: `docs/FAQ.md (Is the dashboard live on GitHub Pages? Is CI running?)`
- Observed: `{"dashboard_file_present": true, "note": "The audit makes no network call. Project docs (docs/FAQ.md) state GitHub Pages is not enabled, so docs/index.html is Pages-ready but unpublished.", "public_url": null}`
- Recommendation: Repo owner: enable GitHub Pages from docs/. Until then, regenerate and open docs/index.html locally.

### 13. Release anchor is tamper evidence, not an identity signature

- Status: **known-gap** · severity low
- Evidence: `python3 -m swarm650 release --verify`
- Observed: `{"note": "There is no private signing key yet; trust comes from the public ledger history. Ledger truncation/full rewrite are caught only against an anchored head/count (verify --expect-head).", "signature_type": "ledger-hash-chain"}`
- Recommendation: Add an Ed25519 signing key over the existing manifest hash (roadmap); the format already has the plug-in point.

### 14. Seeded board votes are self-asserted, not verified identity

- Status: **known-gap** · severity low
- Evidence: `python3 -m swarm650 board list`
- Observed: `{"note": "Self-asserted IDs prove a vote was recorded, not who the voter is. GitHub-verified votes (board import-vote) are tallied separately; tallies are a public signal, not an election.", "self_asserted_votes": 4, "verified_votes": 0}`
- Recommendation: Use github-verified votes for decisions that need identity; keep the two kinds tallied separately.

## What this sample does and does not prove

It proves the public artifacts are internally consistent and
tamper-evident at generation time, and it names the known gaps
(CI not running on GitHub, dashboard not on GitHub Pages, no identity
signing key, self-asserted seeded votes) instead of papering over
them. It does not prove the 10,000 agents are 10,000 large models,
does not certify security, and is a self-audit: the same methodology
applied to a client's workflow is the paid Agent Audit Starter,
delivered against material the client chooses to share — never
their credentials. One honest circularity: this sample describes the
tree at generation time; if a release anchor is appended afterwards,
the ledger grows by one entry and re-running `audit` shows that entry.
