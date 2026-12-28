# Public API and stability promise (v1.0.0; v1.1.0/v1.2.0/v1.3.0/v1.4.0/v1.5.0/v1.7.0/v1.8.0 additions marked; v1.6.0 truth update, no API change)

This document is the contract. It lists every CLI command, its flags
and defaults, what it writes, the JSON formats it reads and writes,
and the exit codes — verified against the v1.0.0 code by running the
commands, with v1.1.0 additions (`simulate`, anchored `verify`)
v1.2.0 additions (`commerce`), v1.3.0 additions (`audit`),
v1.4.0 additions (`dashboard --sample-audit`), and v1.5.0
additions (`intake`), v1.7.0 additions (`audit --target`), and
v1.8.0 additions (`audit --html|--badge|--sarif`)
verified the same way. If this document and the code disagree, that is a bug:
propose it on the board.

## Invocation and conventions

```bash
PYTHONPATH=src python3 -m swarm650 <command> [flags]
```

- Python 3.11+, standard library only, zero dependencies.
- Paths are relative to the current working directory. Defaults
  assume you run from the repository root
  (`transparency/ledger.jsonl`, `board/tasks.json`,
  `registry/workers.json`, `templates/tasks.json`,
  `commerce/offers.json`, `commerce/revenue-ledger.json`,
  `docs/index.html`).
- Successful commands print one JSON document to **stdout**.
  Validation errors print `{"error": "..."}` to **stderr**.
  (`release --verify` additionally prints one human-readable line per
  error to stderr; the JSON on stdout is the machine-readable form.)
- Credits are a local accounting unit for budget caps, not money.
  Commerce prices (v1.2) are real-world service prices in INR/USD,
  but nothing in this project charges, pays, or moves real
  currency: a quote is not a charge and no payment is processed
  here (see `commerce` below and EARNING.md).
- Ledger entries carry **no timestamps** — order is the `seq`
  number and the hash chain, which keeps runs reproducible.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success. For `work`, `template run`, and `board dispatch`: the run was **accepted** (all tasks completed within budget and the reviewer/auditor vote passed). |
| `1` | Verification failed (`verify`, `release --verify` — including a missing or malformed ledger/manifest) or an I/O error. |
| `2` | Usage error (argparse), validation error (`{"error": ...}` on stderr), or a worker run that executed and was recorded but **not accepted** (`work`, `template run`, `board dispatch` — check `accepted` / `stopped_reason` in the JSON). |

Notes, exactly as implemented:

- `demo` exits `0` when it completes; check its `accepted` field.
- `board dispatch` exits `2` when the dispatched run was not
  accepted (the goal stays `in_progress` with the result recorded
  and can be re-dispatched). The dispatch itself is never silent:
  it is in the ledger either way.
- A refusal that happens *before* anything runs (unknown template,
  registry selection violating budget/endpoint policy, role not
  served) exits `2` and writes nothing to the board or ledger.

## Stability promise (1.x)

From v1.0.0, within the 1.x series:

1. **CLI**: command names, flag names, flag defaults, and the exit
   code meanings above do not change. New commands and new optional
   flags may be added.
2. **JSON formats**: every format identifier ending in `/1`
   (`captain650-swarm-board/1`, `...-worker-registry/1`,
   `...-task-templates/1`, `...-release-manifest/1`,
   `...-export/1`, `...-benchmark/1`,
   `...-simulation/1`, `...-offers/1`, `...-quote/1`,
   `...-revenue-ledger/1`, `...-audit-report/1`,
   `...-intake/1`, `...-intake-summary/1`) keeps its required fields and
   their meanings. Changes are **additive only**: new optional
   fields may appear (readers must ignore unknown fields in
   *output*; registry/template *input* validation stays strict, see
   below), existing fields are never removed, renamed, or
   repurposed.
3. **Ledger**: event names and the meaning of existing `data` keys
   do not change; new event types and new `data` keys may be added.
   History is never rewritten — corrections are new entries.
4. **Deterministic algorithms** are part of the API: roster
   generation (seed `captain650`), goal IDs, packet hashes,
   template hashes, the manifest canonical form, and the earned
   reputation formula produce identical results across 1.x.
5. **Python API**: the public names listed at the end of this
   document keep their signatures; new optional keyword arguments
   may be added. Validation failures raise `ValueError`; file
   problems raise `OSError`.

Breaking any of the above requires a **2.0.0** release, a `/2`
format identifier where a format changes, and migration notes in
[CHANGELOG.md](../CHANGELOG.md).

**Deprecation policy**: anything to be removed is first marked
deprecated in this document and the changelog, keeps working for at
least one further minor release, and is removed only in a major
release. One exception: a security fix may tighten validation in a
patch/minor release (for example rejecting a newly understood
secret-shaped value) — documented in the changelog, never silent.

**Not stable**: the dashboard HTML structure, exact error-message
wording (the `{"error": ...}` shape is stable), benchmark timings
and machine fields, and which specific agents a run picks (picks
follow effective reputation and may improve in a minor release;
every pick is recorded in the ledger).

## CLI reference

Shared worker flags (`work`, `template run`, `board dispatch`):

| Flag | Default | Meaning |
|---|---|---|
| `--worker {mock,local}` | `mock` | `mock` = deterministic dry-run, no model/keys/network. `local` = OpenAI-compatible model on your machine. |
| `--registry-worker NAME` | — | Select this worker from the registry instead; budget and endpoint policy still enforced, role coverage checked before anything is logged. |
| `--registry PATH` | `registry/workers.json` | Worker registry file. |
| `--model NAME` | `llama3.1` | Local worker: model name at the endpoint. |
| `--endpoint URL` | `http://localhost:11434/v1` (local) | Operator-configured endpoint; loopback only unless `--allow-remote`. |
| `--timeout SECONDS` | `60` | Local worker per-task timeout. |
| `--allow-remote` | off | Allow a non-loopback endpoint (task prompts will leave this machine). |

### `demo --goal GOAL [--agents 10000] [--ledger PATH]`

Assignment-only run (no workers): Captain650 assigns the default
8-role task plan and records `goal_received`, 8 × `task_assigned`,
and `decision` in the ledger. Output: `goal`, `agents`,
`assignments` (`title`, `role`, `agent`, `squad`), `voters`,
`approvals`, `voter_ids`, `accepted`, `decided_by`.

### `agents [--count 10000]`

Prints `agents`, `squads`, `first` and `last` agent objects
(`id`, `squad`, `role`, `reputation` — the seeded score). Read-only.
`--count` must be positive (exit `2` otherwise).

### `verify [--ledger PATH] [--expect-head HASH] [--expect-entries N]`

Recomputes the hash chain. Output `{"valid": bool, "entries": n}`;
on a missing/malformed ledger, `valid` is `false`, `entries` is
`0`, and an `error` field explains. Exit `0` iff valid, else `1`.
Read-only. With `--expect-head` and/or `--expect-entries` (v1.1,
additive) the output additionally carries `head` (actual head
hash, `null` if the chain is broken), `anchor`
(`{"expect_head", "expect_entries"}`) and `errors` naming each
mismatch; exit `0` iff the chain is intact *and* matches the
anchor. This anchored comparison is what detects ledger
truncation and full-history rewriting, which the chain alone
cannot see (see [SIMULATION.md](SIMULATION.md)).

### `dashboard [--agents 10000] [--ledger PATH] [--out docs/index.html] [--board PATH] [--registry PATH] [--templates PATH] [--offers PATH] [--revenue PATH] [--sample-audit PATH]`

Regenerates the self-contained HTML landing page + dashboard
(`docs/index.html`, live on GitHub Pages at
`https://kunal650.github.io/captain650-swarm/` — see
[PAGES.md](PAGES.md)). Output `{"dashboard": "<out path>"}`.
The page is deterministic from repo state (no timestamps), needs
no JavaScript, and loads no external assets: the only absolute
URLs are `github.com/Kunal650` links plus the page's own
`kunal650.github.io/captain650-swarm` address. Offers/pricing, public
revenue, the sample-audit verdict with its known gaps, board
goals and ledger status are rendered from the same public files
the CLI reads. A missing/invalid registry, template, offers,
revenue, or sample-audit file renders as an empty/unavailable
section rather than failing. (`--offers`/`--revenue` added in
v1.2; `--sample-audit`, default `docs/sample-audit.json`, added
in v1.4.) The dashboard HTML structure itself is not stable
(see above).

### `work --goal GOAL [--budget 100] [--agents 10000] [--constraint TEXT]... [--deadline TEXT] [--ledger PATH]` + worker flags

Runs the default 8-task plan through a worker under a hard budget
cap. The budget and worker are logged (`worker_run_started`) before
any task runs; each task/result packet is hashed into the ledger;
a task whose estimate exceeds the remaining cap is never started
(`budget_exceeded`); a result that overcharges or mismatches is
rejected unpaid; a worker failure logs `worker_error` and spends
nothing on that task. Acceptance needs every task completed within
budget plus a reviewer/auditor majority, workers excluded.
Output: `goal`, `agents`, `worker`, `results` (result packets),
`voters`, `approvals`, `voter_ids`, `accepted`, `decided_by`,
`completed_tasks`, `planned_tasks`, `budget`
(`limit_credits`/`spent_credits`/`remaining_credits`),
`stopped_reason` (`null`, `"budget_exceeded"`, or `"worker_error"`).
Exit `0` iff accepted, else `2`.

### `release [--root .] [--manifest PATH] [--ledger PATH] [--verify]`

Without `--verify`: writes the release manifest and anchors its
SHA-256 in the ledger as a `release` event (idempotent —
regenerating an unchanged release appends nothing). Output:
`version`, `manifest`, `manifest_sha256`, `file_count`,
`test_count`, `ledger_entries_before_release`, `release_event_seq`,
`already_recorded`.
With `--verify`: recomputes every shipped file's hash, the test
count, and the ledger anchor. Output `{"valid": bool, "errors":
[...]}` naming every mismatch. Exit `0` iff valid, else `1`.
Honest scope: the anchor is tamper evidence, not an identity
signature — there is no private key yet.

### `board …` (all take `[--board PATH] [--ledger PATH]`)

Every board mutation writes the board file and its ledger event
together. Goal output is the goal entry plus a computed `tally`
(see Board format). Validation errors exit `2` and change nothing.

- `board propose --title T --proposer NAME [--description TEXT]` —
  deterministic goal ID; moderation limits enforced (title 3–120
  chars, description ≤ 2000, proposer ≤ 64, duplicate open goals
  rejected, ≤ 5 open goals per proposer).
- `board vote --id G-… --voter ID --choice {approve,reject}` —
  self-asserted vote; one vote per person per goal across both
  vote kinds (case-insensitive).
- `board list [--status STATUS]` — `{"goals": [...]}`; status one
  of `proposed`, `voting`, `accepted`, `rejected`, `in_progress`,
  `done`.
- `board close --id G-…` — Captain650 closes voting; quorum 3,
  accepted iff approve > reject (tie rejects).
- `board dispatch --id G-… [--budget N] [--agents 10000]
  [--template ID] [--templates PATH]` + worker flags — runs an
  accepted goal (or retries an unaccepted `in_progress` one).
  Budget defaults to 100, or the template's suggested credits with
  `--template`. Exit `0` iff the run was accepted, else `2`.
- `board note --id G-… --by NAME --text TEXT` — public progress
  note (≤ 1000 chars); changes no status, casts no vote.
- `board import-vote --record PATH|-` — maintainer imports a
  github-verified vote from a PR record fetched from GitHub
  (procedure in [GOVERNANCE.md](../GOVERNANCE.md)). Record format:
  `{"author", "pr_number", "goal_id", "choice", "head_sha",
  "repo"?}`. The tool trusts the record and makes no network call;
  wrong repo, claimed voter ≠ PR author, malformed login/SHA, or a
  PR already imported are rejected (exit `2`). One PR imports at
  most one vote, ever.

### `reputation [--agents 10000] [--top 10] [--agent A00001] [--ledger PATH]`

Earned reputation replayed from the ledger. Output: `formula`,
`agents_registered`, `agents_with_track_record`, `top_earned`
(`agent`, `seeded_score`, `earned_score`, `accepted`,
`completed_not_accepted`, `rejected_over_cap`), and with `--agent`
an `agent` object (earned score, or `null` + note if no outcomes).
Read-only.

### `benchmark [--agents 10000] [--tasks 1000] [--ledger-entries 1000] [--ledger PATH]`

Scale proof as JSON (Benchmark format below). Deterministic work,
honest wall-clock timings. Never writes to the public ledger.
Non-positive parameters exit `2`.

### `simulate [--seed captain650] [--agents 10000] [--scenario NAME]...` (v1.1)

Adversarial/chaos simulation (Simulation format below): fifteen
deterministic seeded scenarios attack budget caps, vote rules, the
registry secrets scan, and the ledger, all in throwaway state —
the public board and ledger are never touched. `--scenario` is
repeatable and selects a subset (reported in canonical order);
unknown names, an empty seed, or `--agents` below 100 exit `2`.
Exit `0` iff every selected scenario's safety property held,
else `1`.

### `export [--out exports] [--agents 10000] [--top 10] [--ledger PATH] [--board PATH]`

Writes `export.json` + five CSVs (Export format below) into the
output directory — prefer outside the repo; generated exports are
not shipped files. Output summary: `out_dir`, `files`, `agents`,
`squads`, `board_goals`, `ledger_entries`, `ledger_valid`.
Refuses (exit `2`, nothing written) if a secrets-shaped field name
appears anywhere in the export.

### `registry …` (all take `[--registry PATH]`)

- `registry list [--role ROLE] [--capability CAP]` — output
  `registry`, `format`, `version`, `workers` (entries sorted by
  name, filtered), `count`, `note`.
- `registry validate` — output `valid`, `registry`, `format`,
  `version`, `workers` (sorted names). Invalid registry exits `2`.
- `registry select [--name NAME] [--role ROLE]
  [--capability CAP] [--budget N] [--endpoint URL]
  [--allow-remote]` — deterministic selection (no-network first,
  then name) respecting cheapest-task-vs-budget and endpoint
  policy. Output: `selected` (full entry), `constructible_here`,
  `role`, `capability`, `budget_credits`, `endpoint`,
  `allow_remote`, `candidates`, `excluded` (name + reasons),
  `note`. No match exits `2` with every exclusion reason.

### `template …` (all take `[--templates PATH]`)

- `template list` — `templates_file`, `format`, `version`,
  `templates` (summaries sorted by ID, incl. `template_sha256`).
- `template show --id ID` — the full template plus
  `template_sha256`.
- `template instantiate --id ID --goal GOAL` — the deterministic
  plan (`template_id`, `template_version`, `template_sha256`,
  `title`, `goal`, `tasks`, `budget_guidance`,
  `acceptance_criteria`, `constraints`) plus `recorded: false` and
  a note. Records nothing.
- `template run --id ID --goal GOAL [--budget N] [--agents 10000]
  [--ledger PATH] [--constraint TEXT]... [--deadline TEXT]` +
  worker flags — budget defaults to the template's suggested
  credits. Records `template_instantiated` before the run starts.
  Output is the `work` output plus `template_id`,
  `template_version`, and a `template` object (`id`, `version`,
  `sha256`, `planned_tasks`). Exit `0` iff accepted, else `2`.

### `commerce …` (v1.2)

The earning engine (model and honest risks:
[EARNING.md](EARNING.md)). All take `[--offers PATH]`; `revenue`
and `orders …` also take `[--revenue PATH]`. Validation errors
exit `2` and change nothing. No commerce command processes a
payment, collects card data, or makes a network call.

- `commerce offers [--validate]` — output `offers_file`,
  `format`, `version`, `offers` (summaries sorted by ID: `id`,
  `name`, `kind`, `billing`, `prices`, `turnaround`,
  `deliverables` count), `count`, `note`. With `--validate`:
  `valid`, `offers_file`, `format`, `version`, `offers` (sorted
  IDs). An invalid catalogue exits `2`.
- `commerce quote --offer ID [--currency {INR,USD}] [--quantity 1]
  [--issued-on YYYY-MM-DD]` — a deterministic quote (Quote
  format below), valid 14 days from issue (default issue date:
  today). Not a charge; taxes/fees explicitly not included.
  Sponsor-chosen offers (null price), unknown offers/currencies,
  and quantities outside 1–100 exit `2`.
- `commerce revenue` — revenue summary computed from the order
  book: `format`, `orders`, `by_status`, `revenue` (per currency
  `gross`/`refunds`/`net`), `by_offer`, `note`. Quoted and
  cancelled orders never count as revenue. Read-only.
- `commerce orders list [--status STATUS]` — `{"orders": [...],
  "count", "note"}`, sorted by order ID; status one of `quoted`,
  `paid`, `delivered`, `refunded`, `cancelled`.
- `commerce orders record --offer ID --amount N
  --customer-hash SHA256 --quote-sha256 SHA256
  [--currency {INR,USD}] [--quantity 1] [--status {quoted,paid}]
  [--recorded-on YYYY-MM-DD]` — maintainer records an order.
  The amount must equal the catalogue total for the quantity;
  the customer is a salted SHA-256 hash and nothing else (names/
  emails are rejected); duplicates (same customer hash + offer +
  quote hash) are refused. Recording `paid` asserts the
  maintainer verified the receipt outside this repo — the tool
  cannot verify real payment (procedure in EARNING.md).
- `commerce orders transition --id ORD-… --to STATUS
  [--note TEXT] [--recorded-on YYYY-MM-DD]` — lifecycle
  `quoted → paid → delivered`, `refunded` after
  `paid`/`delivered`, `cancelled` only from `quoted`; illegal
  transitions exit `2` and change nothing. Notes are public and
  PII/secrets-scanned.

### `audit [--root .] [--agents 10000] [--ledger PATH] [--board PATH] [--registry PATH] [--templates PATH] [--offers PATH] [--revenue PATH] [--manifest PATH] [--markdown|--html|--badge|--sarif] [--target DIR]` (v1.3; `--target` v1.7; renderings v1.8)

Sample/self-audit report (Audit report format below): runs the
Free Transparency Scan / Agent Audit Starter methodology on this
repo's public artifacts — roster determinism, ledger chain,
release manifest, hard budget caps (throwaway state, workers
excluded from the vote), board tallies cross-checked against
ledger vote events, adversarial simulation, registry/template
validation, offer catalogue + quote recomputation + public
revenue, reputation replay, deterministic public export
(throwaway state). Paths are relative to `--root` unless
absolute. Read-only against the tree: no network call, never
writes to the public board or ledger. Findings are `pass`,
`fail`, or `known-gap` (the remaining known gaps are no identity
signing key and self-asserted seeded votes — stated, never
hidden inside a pass; since v1.6.0 the `gap-ci-not-running` and
`gap-dashboard-not-published` findings pass when the workflow file is
present and manifest-hashed / the dashboard file is present,
with live CI/Pages status maintainer-reported because the audit
makes no network call). Deterministic for
a given tree and agent count (no timestamps/timings).
`--markdown` prints the Markdown rendering
(`docs/SAMPLE_AUDIT.md` is that rendering for the shipped
sample) instead of JSON. Since v1.8.0, mutually exclusive
renderings of the same report (self-audit or `--target`):
`--html` prints a standalone accessible HTML report (inline CSS
only, no JavaScript, no external assets/trackers; every
report-derived string HTML-escaped; verdict, severity summary,
findings table, evidence, honest limits, report hash);
`--badge` prints a shields-style SVG badge
("transparency scan: <verdict> · N pass · N gaps · N fail" —
counts only, never "certified"/"secure"; README snippet
`![transparency scan](scan-badge.svg)`); `--sarif` prints SARIF
2.1.0 (see Audit renderings below). All deterministic; exit
codes unchanged. Exit `0` unless a finding fails
(`1`); known gaps do not fail the audit; `--agents` below 100
exits `2`. A broken tree produces `fail` findings, not a crash.

With `--target DIR` (v1.7) the same command runs the Free
Transparency Scan on any local agent-project directory instead
(other audit options are ignored): 14 read-only, offline,
deterministic pattern checks — README/license/security/
contributing presence, CI workflow presence, tests presence,
secret-shaped strings (reported as `file:line` + pattern kind,
the value is never copied into the report; obvious placeholders
are not flagged), committed `.env` files (`.env.example` etc.
are not flagged), transparency/audit-log presence, dependency
manifest presence, TODO/FIXME density, large binary files, and
agent-relevant observations (prompt/system material, tool/
function definitions, budget/rate-limit mentions, human-approval
mentions — phrased as observations, not judgments). No target
code is executed, no network call is made, symlinks are never
followed (nothing outside the target can be read), `.git`/
`node_modules`/virtualenvs are skipped, and file/count/total
caps (512 KiB per file, 5,000 files, 64 MiB read) are noted in
the `target-scan-coverage` finding when hit. `fail` is reserved
for secret-shaped strings or a committed `.env`; missing
docs/tests/CI are `known-gap`s. `--markdown` prints the scan
rendering; `--html`/`--badge`/`--sarif` render it as above.
Exit `0` unless the verdict is `fail` (`1`); a
non-directory target exits `2`.

### `intake …` (v1.5)

The client intake kit (procedure: [RUNBOOK.md](RUNBOOK.md)).
Local only: no network call, nothing recorded, nothing leaves
the machine. Validation errors exit `2`.

- `intake template` — prints a blank intake (Intake format
  below) with placeholder values that themselves validate, so
  the exact expected shape is visible. Edit every field before
  use; the placeholders are not a real customer.
- `intake validate --record PATH|- [--offers PATH]` — validates
  a filled intake and prints the deterministic scoping summary
  (Intake summary format below): suggested offer with stated
  reasons, exact `quote_inputs` for `commerce quote`, readiness
  warnings, next steps. Secrets-shaped and PII-shaped fields
  and values are rejected (including phone/card-shaped digit
  sequences in free text), as are unknown fields, missing
  acknowledgements, and out-of-enum values. A suggestion is not
  a quote, not a charge, and not a promise of availability;
  scope is confirmed in writing before any quote is accepted.

## JSON formats

### Ledger (`transparency/ledger.jsonl`)

One JSON object per line, keys sorted. Entry:
`{"seq", "event", "data", "prev", "hash"}` where `prev` is the
previous entry's hash (`"0" * 64` for the genesis entry) and

```
hash = sha256(prev + canonical_json({seq, event, data, prev}))
```

with canonical JSON = sorted keys, separators `(",", ":")`.
Event catalogue (`data` keys; additive changes only in 1.x):

| Event | Data keys |
|---|---|
| `goal_received` | `goal`, `boss`, `registered_agents`, `note` |
| `task_assigned` | `title`, `role`, `agent`, `squad` |
| `template_instantiated` | `template_id`, `template_version`, `template_sha256`, `acceptance_criteria`, `budget_guidance`, `goal`, `boss`, `worker`, `planned_tasks`, `budget`, `note` |
| `worker_run_started` | `goal`, `boss`, `worker`, `registered_agents`, `planned_tasks`, `task_plan`, `budget`, `constraints`, `deadline`; optionally `template`, `worker_selection` |
| `task_packet` | `packet_hash`, `packet`, `estimated_cost_credits` |
| `result_packet` | `packet_hash`, `packet`, `budget` |
| `budget_exceeded` | `task_id`, `role`, `agent`, `worker`, `budget`, `note`; plus `estimated_cost_credits` (never started) or `result_packet_hash` + `actual_cost_credits` (result rejected) |
| `worker_error` | `task_id`, `role`, `agent`, `worker`, `error`, `budget`, `note` |
| `decision` | `voters`, `approvals`, `voter_ids`, `accepted`, `decided_by`; worker runs add `completed_tasks`, `planned_tasks`, `worker`, `budget`, `stopped_reason`; template runs add `template_id`, `template_version` |
| `board_goal_proposed` | `goal_id`, `title`, `description`, `proposer` |
| `board_vote_cast` | `goal_id`, `voter`, `choice`, `tally`, `voter_identity`; verified votes add `github` (`login`, `pr_number`, `head_sha`, `repo`) |
| `board_status_changed` | `goal_id`, `title`, `from`, `to`, `by`, `reason` |
| `board_voting_closed` | `goal_id`, `title`, `tally`, `outcome`, `closed_by` |
| `board_dispatched` | `goal_id`, `title`, `budget_credits`, `boss`; optionally `template` (`id`, `version`, `sha256`), `worker_selection` |
| `board_result_linked` | `goal_id`, `title`, `result` |
| `board_note_added` | `goal_id`, `title`, `by`, `text`, `status` |
| `release` | `version`, `manifest_path`, `manifest_sha256`, `file_count`, `test_count`, `signed_by`, `signature_type` |

Packets: task packet `{"task_id", "goal", "title", "role",
"agent_id", "constraints", "budget_credits", "deadline", "seed"}`;
result packet `{"task_id", "agent_id", "role", "worker", "output",
"evidence", "cost_credits"}`. `packet_hash` is the SHA-256 of the
packet's canonical JSON. Budget object: `{"limit_credits",
"spent_credits", "remaining_credits"}`.

### Board (`board/tasks.json`, `captain650-swarm-board/1`)

`{"format", "rules", "goals"}`. `rules` records quorum (3),
threshold, voter-identity and moderation text, and who is boss.
Goal: `{"id", "title", "description", "proposer", "status",
"votes", "transitions", "notes", "result"}`. Vote: `{"voter",
"choice", "identity"}` (`identity` is `self-asserted` or
`github-verified`; legacy votes without it count as self-asserted;
verified votes add `github`). Transition: `{"from", "to", "by",
"reason"}` (`from` is `null` for proposal). Note: `{"by", "text"}`.
`result` is `null` until dispatched, then `{"accepted", "worker",
"completed_tasks", "planned_tasks", "budget", "stopped_reason",
"reviewer_approvals", "reviewer_voters"}` plus `template`
(`id`, `version`, `sha256`) for template dispatches.
Computed tally (CLI output and ledger): `{"approve", "reject",
"total", "quorum", "quorum_met", "verified": {approve, reject,
total}, "self_asserted": {approve, reject, total}}`.
Goal ID: `"G-" + sha256(proposer + "\n" + title.lower())[:10]`
(both stripped).

### Worker registry (`registry/workers.json`, `captain650-swarm-worker-registry/1`)

`{"format", "version", "note", "workers"}`. Entry fields (exactly
these; unknown or missing fields are rejected): `name` (lowercase
slug), `kind` (`builtin-dry-run`, `local-model`,
`callable-adapter`, `remote-model` — only the first two are
constructible by this code), `description`, `capabilities`,
`roles` (subset of the 10 roles), `cost_model` (`type`,
`min_credits_per_task`, `max_credits_per_task`, `note`),
`endpoint_policy` (`network`: `none`|`operator-endpoint`,
`loopback_only`, `remote_requires_opt_in`, optional
`default_endpoint`, `note`), `maintainer`, `implementation`,
`needs_operator_key`. Validation rejects secrets-shaped field
names and secret-shaped values anywhere in the file: the registry
must never carry a credential. A listing grants no trust and loads
no code.

### Task templates (`templates/tasks.json`, `captain650-swarm-task-templates/1`)

`{"format", "version", "note", "templates"}`. Template fields
(exactly these): `id` (lowercase slug), `version` (positive int),
`title`, `description`, `goal_hint`, `roles` (list of
`{"role", "task"}`, ≤ 32 steps), `budget_guidance`
(`suggested_credits`, `minimum_credits`, `note`),
`acceptance_criteria`, `constraints`. Same secrets scan as the
registry. `template_sha256` is the SHA-256 of the template's
canonical JSON.

### Release manifest (`transparency/release-manifest.json`, `captain650-swarm-release-manifest/1`)

Canonical JSON bytes (sorted keys, separators `(",", ":")`, LF at
end). Fields: `format`, `version`, `files` (repo-relative path →
SHA-256 of every shipped file), `file_count`, `ledger`
(`path`, `head`, `entries` — the ledger state *before* the release
event), `test_count`, `signature` (`type: "ledger-hash-chain"`,
`algorithm: "sha256"`, `note`). Excluded from `files`: the manifest
itself, the ledger (covered by head + count),
`.github/workflows/ci.yml` (not published on GitHub yet — see
[FAQ](FAQ.md)), and VCS/cache noise. The manifest's own SHA-256 is
anchored in the ledger `release` event.

### Export (`captain650-swarm-export/1`)

`export.json`: `{"format", "version", "roster", "board", "ledger",
"note"}` — roster summary (`agents`, `squads`, `roles`,
`roster_sha256`, `squad_summary`, `role_summary`,
`reputation_leaders`, `agents_with_track_record`,
`reputation_note`), board (`goals` with tallies, sorted by ID;
`goal_count`; `by_status`), ledger (`path`, `valid`, `entries`,
`head`, `event_counts`, `releases`). Deterministic: same state,
identical bytes. CSV tables (LF endings, fixed columns):
`roster_squads.csv` (`squad`, `agents`, one column per role,
`seeded_reputation_min/max`), `roster_roles.csv` (`role`,
`agents`, `seeded_reputation_min/max/mean`),
`reputation_leaders.csv` (`agent`, `seeded_score`, `earned_score`,
`accepted`, `completed_not_accepted`, `rejected_over_cap`),
`board_goals.csv` (`id`, `title`, `proposer`, `status`, `approve`,
`reject`, `verified_approve/reject`,
`self_asserted_approve/reject`, `quorum_met`, `notes`),
`ledger_events.csv` (`event`, `count`).

### Benchmark (`captain650-swarm-benchmark/1`)

`{"format", "version", "machine" {python, system, machine,
cpu_count}, "parameters" {agents, tasks, ledger_entries, ledger},
"benchmarks": [...], "note"}` with four entries —
`roster_generation`, `ledger_verification`, `worker_dispatch`,
`reputation_replay` — each carrying deterministic counts/hashes/
credits plus `seconds` and per-second rates. The deterministic
fields are stable across 1.x for identical parameters; timings
and `machine` are not.

### Simulation (`captain650-swarm-simulation/1`, v1.1)

`{"format", "version", "seed", "agents", "scenarios", "summary",
"all_held", "note"}`. Each scenario: `{"name", "attack",
"property", "expected", "observed", "held"}`. Scenario names are
stable within 1.x (new scenarios may be added): `worker_overcharge`,
`worker_mismatched_result`, `worker_error_mid_run`,
`worker_estimate_error`, `budget_exhaustion`, `vote_tie_rejects`,
`quorum_failure`, `duplicate_vote`, `duplicate_pr_import`,
`registry_secret_field`, `registry_secret_value`,
`ledger_mid_chain_edit`, `ledger_reorder`, `ledger_truncation`,
`ledger_rewrite_rehash`. Deterministic for a given seed and agent
count. The two ledger scenarios report `chain_alone_valid: true`
with `anchored_valid: false` — truncation and rewriting are
invisible to the chain alone, by design of hash chains, and the
output says so.

### Offer catalogue (`commerce/offers.json`, `captain650-swarm-offers/1`, v1.2)

`{"format", "version", "note", "offers"}`. Offer fields (exactly
these; unknown or missing fields are rejected): `id` (lowercase
slug), `name`, `kind` (`scan`, `audit`, `work-pack`, `retainer`,
`sponsorship`), `description`, `prices` (exactly `INR` and `USD`,
non-negative integers in whole rupees/dollars; `null` only for a
sponsorship offer), `billing` (`free`, `one-time`, `monthly`,
`sponsor-chosen`; free requires zero prices), `turnaround`,
`deliverables`, `limits`, `refund_terms`, `cancellation_terms`.
Validation rejects secrets-shaped and PII-shaped field names and
secret/email-shaped values anywhere in the file.

### Quote (`captain650-swarm-quote/1`, v1.2)

Output of `commerce quote`: `{"format", "offer_id", "offer_name",
"kind", "billing", "currency", "unit_price", "quantity", "total",
"issued_on", "valid_until", "turnaround", "deliverables",
"limits", "refund_terms", "cancellation_terms", "taxes_and_fees",
"payment", "note", "quote_sha256"}`. `quote_sha256` is the
SHA-256 of the quote's canonical JSON with the hash field
excluded; `valid_until` is 14 days after `issued_on`. A quote is
not a charge and records nothing.

### Revenue ledger (`commerce/revenue-ledger.json`, `captain650-swarm-revenue-ledger/1`, v1.2)

`{"format", "version", "note", "orders"}` — shipped empty (zero
orders, zero revenue). Order fields (exactly these): `order_id`
(`"ORD-" + sha256(customer_hash + "\n" + offer_id + "\n" +
quote_sha256)[:10]`), `offer_id`, `currency` (`INR`|`USD`),
`amount`, `quantity`, `quote_sha256`, `customer_hash` (both
SHA-256 hex; the customer is never named), `status`, `history`
(list of `{"status", "on", "note"?}`, starting `quoted` or
`paid`, legal transitions only, last step equals `status`).
Validation rejects unknown fields, PII-shaped fields, and
email/secret-shaped values. Revenue summary: gross counts
`paid`/`delivered`/`refunded` amounts, refunds count `refunded`
amounts, net is gross minus refunds, per currency and per offer.

### Audit report (`captain650-swarm-audit-report/1`, v1.3)

Output of `audit`: `{"format", "version", "subject" {name, root,
agents_audited, kind, note}, "methodology" {offers, checks,
network_calls, writes_to_public_state, note}, "findings",
"summary", "verdict", "note", "report_sha256"}`. Each finding:
`{"id", "title", "status", "severity", "observed",
"evidence_command", "recommendation"}` with status `pass` |
`fail` | `known-gap` and severity `info` | `low` | `medium` |
`high`. Finding IDs are stable within 1.x (new checks may be
added): `roster-determinism`, `ledger-chain`,
`release-manifest`, `budget-caps`, `vote-integrity`,
`adversarial-simulation`, `registry-and-templates`,
`offers-quotes-revenue`, `reputation-replay`, `public-export`,
`gap-ci-not-running`, `gap-dashboard-not-published`,
`gap-no-identity-signing-key`, `gap-self-asserted-votes`.
(The two `gap-` IDs above are retained for 1.x stability even
though both findings are `pass` since v1.6.0 — CI running,
Pages live; only the last two remain known gaps.)
Summary: `{"total", "pass", "fail", "known_gaps",
"open_by_severity"}`; verdict is `pass`,
`pass-with-known-gaps`, or `fail`. `report_sha256` is the
SHA-256 of the report's canonical JSON with the hash field
excluded. The shipped sample is `docs/sample-audit.json` with
Markdown twin `docs/SAMPLE_AUDIT.md`; a sample describes the
tree at generation time (the release anchor appended afterwards
grows the ledger by one entry). The `--target` variant (v1.7)
uses the same format and summary/verdict rules; `subject` is
`{name, kind, note}` (directory base name only, no machine
paths), `methodology` adds `executes_target_code: false`, and
finding IDs are `target-docs`, `target-ci`, `target-tests`,
`target-secrets`, `target-env-files`,
`target-transparency-log`, `target-dependency-manifest`,
`target-todo-density`, `target-large-binaries`,
`target-agent-prompts`, `target-agent-tools`,
`target-budget-limits`, `target-human-approval`,
`target-scan-coverage`.

### Audit renderings (v1.8)

`--html`: standalone HTML document (see command above); no JSON
format is promised for it, but it always carries the verdict,
summary counts, every finding ID/status/severity, the honest
limits text and `report_sha256`. `--badge`: SVG image; the
visible text is exactly `transparency scan` and
`<verdict> · <pass> pass · <known_gaps> gaps · <fail> fail`.
`--sarif`: SARIF 2.1.0 log — `{"$schema", "version": "2.1.0",
"runs": [{"tool": {"driver": {"name": "Captain650 Swarm
Transparency Scan", "version", "informationUri", "rules":
[one per finding: id, descriptions, help = recommendation,
default level by severity]}}, "results": [non-pass findings
only: ruleId, kind `fail`|`review`, level
`error`|`warning`|`note`, message, partialFingerprints
(report hash + finding id), locations with `file:line` where
observed (secret hits, `.env` files, large binaries),
properties], "properties": {verdict, summary, report_sha256,
note}}]}`. Upload to the GitHub Security tab with
`github/codeql-action/upload-sarif`. No secret values exist in
the report, so none appear in any rendering.

### Intake (`captain650-swarm-intake/1`, v1.5)

Input to `intake validate`; output of `intake template`. Fields
(exactly these; unknown fields are rejected, `constraints` is
the only optional one): `format`, `requested_offer` (a
requestable offer ID — `free-scan`, `agent-audit-starter`,
`swarm-work-pack`, `transparency-audit-pro`,
`assurance-retainer` — or `not-sure`; sponsorship has nothing to
scope and is refused), `intent` (`assess-transparency`,
`produce-deliverable`, `ongoing-assurance`, `not-sure`),
`currency` (`INR`|`USD`), `workflows` (integer 1–10),
`team_size` (`solo`, `2-5`, `6-20`, `21+`), `agent_stack`
(non-empty list from `custom-python`, `langchain`, `crewai`,
`autogen`, `openai-agents`, `mcp`, `local-models`, `other`,
`none-yet`; `none-yet` cannot combine), `material_available`
(non-empty list from `public-repo`,
`private-repo-description`, `architecture-doc`,
`sample-logs-redacted`, `screenshots-redacted`,
`goal-statement`, `none-yet`; `none-yet` cannot combine),
`records_today` (`none`, `spreadsheets`, `provider-dashboard`,
`custom-logs`, `hash-chained-ledger`, `not-sure`),
`budget_controls` (`none`, `manual`, `provider-limits`,
`hard-caps-in-code`, `not-sure`), `timeline` (`exploring`,
`this-month`, `this-quarter`, `urgent`), `goal_summary`
(non-empty, ≤ 500 chars), `constraints` (≤ 5 strings, ≤ 200
chars each), `acknowledgements` (exactly
`nothing_sensitive_shared` and `understand_issue_is_public`,
both `true`). There is deliberately no field for a name, email,
or credential; validation rejects secrets-shaped and
PII-shaped fields/values anywhere in the document. The GitHub
issue template
(`.github/ISSUE_TEMPLATE/audit_work_pack_request.md`) mirrors
these fields.

### Intake summary (`captain650-swarm-intake-summary/1`, v1.5)

Output of `intake validate`: `{"format", "valid",
"intake_sha256", "requested_offer", "suggested_offer",
"suggested_offer_name", "suggestion_reasons", "quote_inputs"
{offer_id, currency, quantity, unit_price, total, command},
"scoping", "readiness" {material_ready, warnings},
"next_steps", "privacy", "note"}`. Deterministic for a given
intake and catalogue. Suggestion rules: a requested offer is
kept and sized by quantity (workflows per unit from the
catalogue limits: 1 for scan/starter/work-pack/retainer, 3 for
Audit Pro; retainer quantity is months); `not-sure` resolves by
intent (`produce-deliverable` → work packs,
`ongoing-assurance` → retainer), then scope (≥ 2 workflows →
Audit Pro; one workflow with no material/records yet → free
scan; otherwise Audit Starter). `intake_sha256` is the SHA-256
of the intake's canonical JSON. Records nothing.

## Python API

Stable public surface (signatures preserved across 1.x; validation
raises `ValueError`):

- `swarm650.__version__`
- `swarm650.agents`: `ROLES`, `Agent`, `generate_roster(count=10000, seed="captain650")`
- `swarm650.ledger`: `Ledger(path).append(event, data)`, `verify(path) -> (bool, int)`, `GENESIS`; v1.1 adds `head_hash(path)`, `verify_anchored(path, expect_head=None, expect_entries=None)`
- `swarm650.orchestrator`: `Captain650(agent_count=10000, ledger_path=...).run_goal(goal)`, `.run_goal_with_workers(goal, budget_credits=100, worker=None, constraints=(), deadline="", task_plan=None, template=None, worker_selection=None)`, `TASK_PLAN`
- `swarm650.workers`: `TaskPacket`, `ResultPacket`, `Budget`, `MockWorker`, `CallableWorkerAdapter`, `LocalModelWorker`, `WorkerError`, `Worker` (protocol: `name`, `estimate_cost(task)`, `run(task)`)
- `swarm650.board`: `Board(board_path, ledger_path)` with `propose`, `vote`, `import_verified_vote`, `close`, `dispatch`, `note`, `list`, `view`, `save`; `tally(entry)`, `goal_id(title, proposer)`, `QUORUM`, `STATUSES`, `CHOICES`
- `swarm650.reputation`: `load_entries`, `outcome_counts`, `earned_score`, `earned_scores`, `apply_reputation`, `reputation_report`, `FORMULA`
- `swarm650.registry`: `load_registry`, `validate_registry`, `list_workers`, `select_worker`, `build_worker`, `assert_no_secrets`
- `swarm650.templates`: `load_templates`, `validate_templates`, `list_templates`, `get_template`, `template_hash`, `instantiate`, `run_template`
- `swarm650.release`: `build_manifest`, `write_release`, `verify_release`, `shipped_files`, `count_tests`, `canonical_bytes`
- `swarm650.export`: `build_export`, `write_export`, `assert_no_secret_fields`
- `swarm650.benchmark`: `run_benchmark`
- `swarm650.simulate` (v1.1): `run_simulation(seed="captain650", agents=10000, scenarios=None)`, `SCENARIO_NAMES`, `SIMULATION_FORMAT`
- `swarm650.commerce` (v1.2): `load_offers`, `validate_offers`, `list_offers`, `get_offer`, `make_quote`, `verify_quote`, `quote_hash`, `load_revenue`, `validate_revenue`, `revenue_summary`, `OrderBook(revenue_path, offers_path)` with `record`, `transition`, `list`, `summary`, `save`; `assert_no_pii`, `CURRENCIES`, `ORDER_STATUSES`, `TRANSITIONS`
- `swarm650.intake` (v1.5): `intake_template`, `validate_intake`, `summarize_intake(intake, offers_path=...)`, `intake_hash`, `INTAKE_FORMAT`, `INTAKE_SUMMARY_FORMAT`, `REQUESTABLE_OFFERS`, `INTENTS`, `TEAM_SIZES`, `AGENT_STACKS`, `MATERIAL_KINDS`, `RECORDS_TODAY`, `BUDGET_CONTROLS`, `TIMELINES`
- `swarm650.audit` (v1.3): `run_audit(root='.', agents=10000, ledger=..., board=..., registry=..., templates=..., offers=..., revenue=..., manifest=...)`, `render_audit_markdown`, `report_hash`, `verify_audit_report`, `AUDIT_FORMAT`
- `swarm650.target_audit` (v1.7): `run_target_audit(target)`, `render_target_audit_markdown`
- `swarm650.audit_render` (v1.8): `render_audit_html(report)`, `render_audit_badge(report)`, `audit_to_sarif(report)`
- `swarm650.dashboard`: `render_dashboard`, `write_dashboard`
- `swarm650.cli`: `main(argv=None) -> int` (the exit codes above)

Anything prefixed with `_` is private and may change in any release.
