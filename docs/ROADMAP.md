# Roadmap

- [x] v0.1 Deterministic 10,000-agent roster
- [x] v0.1 Hash-chained public transparency ledger
- [x] v0.1 Captain650 orchestrator + CLI + tests + CI
- [x] v0.2 Public web dashboard (roster, ledger, assignments) — `python3 -m swarm650 dashboard`
- [x] v0.3 Model-backed worker adapters with budget caps — `python3 -m swarm650 work --goal "..." --budget 100` (deterministic mock worker; real providers plug in as adapters)
- [x] v0.4 Signed releases and reproducible builds — `python3 -m swarm650 release` / `release --verify` (canonical manifest, ledger-anchored hash; tamper-evident, not an identity key yet)
- [x] v0.5 Community task board: public goals, public votes — `python3 -m swarm650 board propose|vote|list|close|dispatch` (file-based board in `board/tasks.json`, quorum 3, strict majority, ledger-logged; voter IDs self-asserted for now)

- [x] v0.6 Five-minute public audit guide — `docs/AUDIT.md` (seeded board goal, shipped while still voting; see the note on the goal)
- [x] v0.6 Local-model worker adapter example, zero required dependencies — `python3 -m swarm650 work --worker local` (loopback-only by default; seeded board goal, shipped while still voting)
- [x] v0.6 Agent reputation earned from ledger outcomes — `python3 -m swarm650 reputation` (seeded score only until an agent has a track record)
- [x] v0.6 Board progress notes — `board note` marks shipped work without faking votes or closing goals below quorum

- [x] v0.7 Verified voter identity tooling — `board import-vote` binds a vote to the GitHub username on the PR that cast it; verified and self-asserted tallied separately (seeded board goal, shipped while still voting; maintainer fetch procedure in GOVERNANCE.md)
- [x] v0.7 Board moderation — length limits, duplicate open goals rejected, open-goal rate limit per proposer, all enforced in code
- [x] v0.7 Community-ready repo — GOVERNANCE.md, SECURITY.md, CODE_OF_CONDUCT.md, issue/PR templates

- [x] v0.8 Scale proof — `python3 -m swarm650 benchmark` (10,000-agent roster, ledger verification throughput, 1,000 budget-capped mock tasks, reputation replay; deterministic work, honest timings; docs/PERFORMANCE.md)
- [x] v0.8 Public data exports — `python3 -m swarm650 export --out DIR` (deterministic JSON + CSV of roster summary, board state, ledger summary; secrets-shaped fields refused)

- [x] v0.9 Worker plugin registry — `registry/workers.json` + `python3 -m swarm650 registry list|validate|select` (public descriptions with capabilities/roles/cost model/endpoint policy/maintainer; secrets-shaped fields and values rejected; selection respects budget caps and loopback policy; a listing grants no trust and loads no code)
- [x] v0.9 Task template library — `templates/tasks.json` + `python3 -m swarm650 template list|show|instantiate|run` (versioned public plans with role sequences, budget guidance, acceptance criteria; instantiation recorded in the ledger when run)

- [x] v1.0.0 Stability milestone — public API contract and 1.x stability promise (`docs/API.md`: every CLI command, exit codes, JSON formats, deprecation policy), honest FAQ (`docs/FAQ.md`), runnable end-to-end example (`examples/end_to_end.py`, walkthrough `docs/END_TO_END.md`), board dispatch through a task template + registry-selected worker (`board dispatch --template ID --registry-worker NAME`), consistent CLI exit codes

- [x] v1.1.0 Adversarial/chaos simulation — `python3 -m swarm650 simulate` (15 deterministic seeded scenarios attacking budget caps, vote rules, registry secrets scan and the ledger, in throwaway state; expected vs observed JSON; docs/SIMULATION.md) plus anchored ledger verification (`verify --expect-head/--expect-entries`) after the simulation proved truncation and full-rewrite attacks are invisible to the chain alone

- [x] v1.2.0 Earning engine — `python3 -m swarm650 commerce offers|quote|revenue|orders` (validated public offer catalogue `commerce/offers.json`: free scan ₹0/$0, Agent Audit Starter ₹4,999/$99, Swarm Work Pack ₹9,999/$199, Transparency Audit Pro ₹49,999/$999, Assurance Retainer ₹24,999/mo/$499/mo, GitHub Sponsors; deterministic hash-verifiable quotes, not charges; privacy-safe order book with customers only as a salted hash; public revenue ledger `commerce/revenue-ledger.json` starting at zero, no fake sales; docs/EARNING.md + docs/LAUNCH.md 30-60-90 day plan)

- [x] v1.3.0 Sample audit + outreach kit — `python3 -m swarm650 audit [--markdown]` (the Free Transparency Scan / Agent Audit Starter methodology run on this repo itself: 14 findings with severity, evidence commands and recommendations, verdict pass-with-known-gaps — at v1.3.0: CI not running, no Pages URL, no identity signing key, self-asserted seeded votes (CI/Pages gaps closed in v1.6.0); `docs/SAMPLE_AUDIT.md` + `docs/sample-audit.json`, hash-verifiable, no invented client) and `docs/OUTREACH.md` (honest launch drafts for GitHub/X/LinkedIn/Indie Hackers/Product Hunt, permission-based DM/email templates, pricing one-pager, objection FAQ; drafts only at v1.3.0 — launch announcement since posted as issue #1 — revenue stated as zero)

- [x] v1.4.0 Landing page + dashboard polish — `docs/index.html` regenerated by `python3 -m swarm650 dashboard` as a proper landing page (honest hero: 10,000 deterministic lightweight agents, not LLMs; offers/pricing, sample-audit verdict with known gaps, revenue at zero, board goals, ledger status, docs links; semantic/accessible HTML, no JavaScript, no external assets or trackers — only github.com/Kunal650 links, enforced by tests), sister-project cross-link to Captain650 Janata (separate repo/ledger/revenue), and `docs/PAGES.md` with the exact GitHub Pages + CI enable steps (neither was live at v1.4.0; both went live 2026-12-27, see v1.6.0)

- [x] v1.5.0 Client intake + delivery runbook — `python3 -m swarm650 intake template|validate` (non-sensitive scoping JSON, `captain650-swarm-intake/1`; secrets/PII-shaped fields and values rejected in code; deterministic scoping summary with suggested offer, stated reasons and exact quote inputs; local only, records nothing), audit/work-pack GitHub issue template (public-issue warning: scoping facts only, never secrets or customer data), and `docs/RUNBOOK.md` (inquiry → free scan → quote → external payment verification → order record → delivery → public revenue → refund, exact commands, per-offer time budgets, quality checklist, what is never promised)

- [x] v1.6.0 Truth update — GitHub Pages live at kunal650.github.io/captain650-swarm and CI running on GitHub (workflow added via web UI 2026-12-27, run #1 started; launch announcement issue #1, daily issue watch); sample-audit CI/Pages findings flipped from known gaps to pass (live status maintainer-reported, audit stays offline), verdict pass-with-known-gaps with 2 remaining gaps (no identity signing key, self-asserted seeded votes); `.github/workflows/ci.yml` hashed in the release manifest; docs/dashboard updated to match reality

- [x] v1.7.0 Target audit — `python3 -m swarm650 audit --target DIR` makes the free Transparency Scan real for client repos: 14 read-only offline deterministic pattern checks on any local directory (docs/CI/tests, secret-shaped strings by location only, committed `.env`, transparency log, dependency manifest, TODO density, large binaries, prompt/tool/budget/human-approval observations), no target code executed, symlinks never followed, caps noted; JSON + Markdown in the audit report format

- [x] v1.8.0 Client-deliverable scan renderings — `audit [--target DIR] --html|--badge|--sarif`: standalone accessible HTML report (inline CSS, no JavaScript/external assets, target-derived strings escaped), shields-style SVG badge (verdict + counts only, never "certified"/"secure"), SARIF 2.1.0 for the GitHub Security tab (non-pass findings as results, `file:line` locations where observed, no secret values); deterministic, exit codes unchanged

## Post-1.0 (chosen by Captain650, open to board votes)

- [x] Publish the dashboard on GitHub Pages and get CI running — done 2026-12-27 (Pages live at kunal650.github.io/captain650-swarm; CI workflow added via web UI, run #1 started; see docs/PAGES.md)
- [ ] Real release signing key (Ed25519) signing the existing manifest hash
- [ ] Signed votes (cryptographic, beyond GitHub-PR binding)
- [ ] Reputation-weighted reviewer votes, with the weighting itself ledger-visible
- [ ] More worker adapter examples (other local runtimes), still zero required dependencies
- [ ] Dashboard views for exports/benchmarks, generated from the same public data
- [ ] First real orders through the earning engine (docs/LAUNCH.md; revenue stays reported as zero until the ledger says otherwise)
