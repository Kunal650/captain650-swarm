# Five-minute public audit guide

You don't have to trust Captain650. With a fresh clone and Python 3.11+
(no dependencies to install), you can verify the roster, the ledger,
the release, the budget caps, the board votes, agent reputation,
benchmarks, public data exports, the worker registry, the
task templates, the end-to-end example, the adversarial
simulation, the earning engine (offers, quotes, public
revenue), the sample self-audit report, the landing page, and
the client intake kit, and the
target audit that scans any local directory
(and its HTML/badge/SARIF renderings) yourself in about five minutes. Every expected output below
was produced by running these exact commands against v1.8.0.

```bash
git clone https://github.com/Kunal650/captain650-swarm
cd captain650-swarm
export PYTHONPATH=src
```

## 1. The 10,000-agent roster is deterministic (~30 seconds)

```bash
python3 -m swarm650 agents --count 10000
```

Expected: `"agents": 10000`, `"squads": 100`, first agent `A00001`
(squad 0, planner, seeded reputation 79), last agent `A10000`
(squad 99, operator, seeded reputation 73).

Stronger: hash the whole roster twice — identical both times.

```bash
python3 - <<'PY'
import hashlib, json
from swarm650.agents import generate_roster
for run in (1, 2):
    roster = generate_roster(10000)
    digest = hashlib.sha256(json.dumps(
        [a.to_dict() for a in roster], sort_keys=True).encode()).hexdigest()
    print(run, len(roster), digest)
PY
```

Expected, both lines identical:

```
1 10000 f5056ed9270e2eb7421b39dd44407525799d66be30bab3b6e3c661af9046496c
2 10000 f5056ed9270e2eb7421b39dd44407525799d66be30bab3b6e3c661af9046496c
```

There are no hidden agents: the roster is a pure function of the seed.

## 2. The transparency ledger chain is intact (~10 seconds)

```bash
python3 -m swarm650 verify --ledger transparency/ledger.jsonl
```

Expected at v1.8.0 (the count grows with later versions; `valid` is
the invariant):

```json
{"valid": true, "entries": 58}
```

Every entry hashes its predecessor, so editing any past goal, vote, or
decision breaks this check. Try it on a copy if you like — change one
character in a middle line and `valid` becomes `false`.

## 3. The release manifest matches the shipped files (~10 seconds)

```bash
python3 -m swarm650 release --verify
```

Expected:

```json
{
  "valid": true,
  "errors": []
}
```

This recomputes the SHA-256 of all 79 shipped files (since
v1.6.0 including `.github/workflows/ci.yml`), checks them
against `transparency/release-manifest.json`, and checks that the
manifest's own hash is anchored in the ledger as a `release` event.
Change any shipped file and this fails, naming the file. Honest
scope: the anchor is tamper evidence, not an identity signature —
there is no private key yet, and the docs say so wherever the word
"signed" appears.

## 4. Budget caps are hard (~30 seconds)

These runs write to a throwaway ledger in `/tmp`, so your clone stays
clean. First, a budget too small for the goal:

```bash
python3 -m swarm650 work --goal "Design a public AI research lab" \
    --budget 20 --ledger /tmp/audit-ledger.jsonl
echo "exit=$?"
```

Expected: `"accepted": false`, `"completed_tasks": 2` of 8,
`"stopped_reason": "budget_exceeded"`, budget spent exactly
20 of 20 credits, and `exit=2`. The run stopped *before* overspending
and logged a `budget_exceeded` event instead.

Now the same goal with room to finish (fresh throwaway ledger):

```bash
rm -f /tmp/audit-ledger.jsonl
python3 -m swarm650 work --goal "Design a public AI research lab" \
    --budget 100 --ledger /tmp/audit-ledger.jsonl
echo "exit=$?"
```

Expected: `"accepted": true`, `"completed_tasks": 8` of 8,
`"approvals": 78` of `"voters": 101`, 70 of 100 credits spent,
`exit=0`. The eight workers (`A00251`, `A00622`, `A00693`, `A00725`,
`A00178`, `A00097`, `A00046`, `A00884`) are not among the 101
reviewer/auditor voters — builders cannot approve their own work.
Every task packet, result packet, and the decision are in
`/tmp/audit-ledger.jsonl`, hash-chained:

```bash
python3 -m swarm650 verify --ledger /tmp/audit-ledger.jsonl
# {"valid": true, "entries": 18}
```

## 5. Board votes match the ledger (~1 minute)

```bash
python3 -m swarm650 board list
```

Expected at v1.8.0: four seeded goals, each `status: "voting"` with
tally 1 approve / 0 reject, quorum 3 not met — and each tally breaks
down as 0 github-verified / 1 self-asserted. Three of them carry a
progress note saying the work shipped (local-model adapter and this
audit guide in v0.6, verified-vote tooling in v0.7) while the goal
stays voting. That is deliberate: shipping under Captain650's
mandate does not invent votes or close a goal below quorum.

Cross-check the board file against the ledger — tallies must agree:

```bash
python3 - <<'PY'
import json, collections
board = json.load(open('board/tasks.json'))
entries = [json.loads(l) for l in open('transparency/ledger.jsonl') if l.strip()]
votes = collections.Counter()
for e in entries:
    if e['event'] == 'board_vote_cast':
        votes[(e['data']['goal_id'], e['data']['choice'])] += 1
for g in board['goals']:
    print(g['id'], g['status'],
          'board', sum(1 for v in g['votes'] if v['choice']=='approve'),
          sum(1 for v in g['votes'] if v['choice']=='reject'),
          'ledger', votes[(g['id'],'approve')], votes[(g['id'],'reject')],
          'notes', len(g.get('notes', [])))
print('board events in ledger:',
      sum(1 for e in entries if e['event'].startswith('board_')))
PY
```

Expected:

```
G-51fac1605f voting board 1 0 ledger 1 0 notes 0
G-5f8fb2b8b7 voting board 1 0 ledger 1 0 notes 1
G-a6ffd34bc0 voting board 1 0 ledger 1 0 notes 1
G-731cad9303 voting board 1 0 ledger 1 0 notes 1
board events in ledger: 15
```

Honest limit: the seeded votes above are self-asserted. Since v0.7 a
vote can instead be github-verified — imported by a maintainer from
the PR that cast it (`board import-vote`, procedure in
GOVERNANCE.md), stored with PR number and head SHA, and tallied
separately. The tool trusts the record it is handed; the maintainer
fetch from GitHub is the verification, and the stored PR reference
makes a forged import detectable. Try the rejection paths yourself
on a copy: a record for the wrong repo, a claimed voter who is not
the PR author, or the same PR imported twice all fail loudly.

## 6. Earned reputation replays from the ledger (~30 seconds)

```bash
python3 -m swarm650 reputation --top 3 --agent A00046
```

Expected: `"agents_with_track_record": 8`, and the top earned scores
are 92 (seeded 100, 1 accepted result, 0 failures) — including
`A00046`. The formula is printed in the output and documented in
`src/swarm650/reputation.py`: agents with worker outcomes are scored
from those outcomes only; everyone else keeps the seeded score. No
hidden database — delete the ledger and the track records are gone,
which is exactly why the ledger is public and hash-chained.

## 7. Benchmarks and public data exports (~30 seconds)

```bash
python3 -m swarm650 benchmark
```

Expected: four benchmarks (`roster_generation`,
`ledger_verification`, `worker_dispatch`, `reputation_replay`).
The deterministic fields must match exactly — roster hash
`f5056ed9…` (section 1), synthetic ledger 1,000 entries `valid`,
dispatch `completed_tasks: 1000` of 1000 with
`spent_credits: 9915` of a 15,000 cap and 2,002 throwaway-ledger
entries, reputation replay over those 2,002 entries finding 1,000
agents with track records. The `seconds` and per-second fields
are your machine's wall clock and will differ; that is the honest
part. Methodology and a dated example run:
[docs/PERFORMANCE.md](PERFORMANCE.md). Benchmarking never writes
to the public ledger — re-run section 2 and the count is unchanged.

```bash
rm -rf /tmp/swarm650-export
python3 -m swarm650 export --out /tmp/swarm650-export
ls /tmp/swarm650-export
```

Expected summary: `"agents": 10000`, `"squads": 100`,
`"board_goals": 4`, `"ledger_entries": 58`,
`"ledger_valid": true`, and six files (`export.json`,
`board_goals.csv`, `ledger_events.csv`,
`reputation_leaders.csv`, `roster_roles.csv`,
`roster_squads.csv`). Export twice and diff: identical bytes.
The export scans itself for secrets-shaped field names and
refuses to write if one appears.

## 8. Worker registry and task templates (~30 seconds)

```bash
python3 -m swarm650 registry validate
python3 -m swarm650 registry select --role researcher --budget 100
python3 -m swarm650 registry select --capability model --endpoint https://example.com/v1
echo "exit=$?"
```

Expected: validation reports `"valid": true` with workers
`["local-model", "mock"]`. Selecting by role picks `mock` — the
deterministic no-network worker is preferred, candidates
`["mock", "local-model"]`. Selecting a model worker for a
non-loopback endpoint without `--allow-remote` is refused:
`exit=2` and an error naming the opt-in. A registry listing
describes a worker; it grants no trust, loads no code, and
validation rejects secrets-shaped fields and values — try adding
an `api_key` field to a copy of `registry/workers.json` and
`registry validate --registry copy.json` fails.

```bash
python3 -m swarm650 template list
rm -f /tmp/audit-template-ledger.jsonl
python3 -m swarm650 template run --id research-brief \
    --goal "What makes a public AI swarm trustworthy?" \
    --ledger /tmp/audit-template-ledger.jsonl
echo "exit=$?"
python3 -m swarm650 verify --ledger /tmp/audit-template-ledger.jsonl
```

Expected: five templates (`audit-checklist`, `code-review`,
`doc-draft`, `research-brief`, `test-plan`). The run is
`"accepted": true`, 5 of 5 tasks, `"approvals": 78` of
`"voters": 101`, 52 of the template's suggested 100 credits spent,
`exit=0`, and the throwaway ledger verifies with 13 entries — the
first of which is a `template_instantiated` event carrying the
template ID, version, SHA-256, goal, budget and acceptance
criteria, recorded before the run started. The five workers are
not among the voters. `template instantiate` prints the same plan
and records nothing.

## 9. End to end, in a throwaway directory (~30 seconds)

```bash
PYTHONPATH=src python3 examples/end_to_end.py
```

Expected: seven numbered steps ending in a JSON summary with
`"status": "done"`, `"goal_id": "G-b7ffbbf1d0"`,
`"template": "research-brief"`, `"worker": "mock"`,
`"completed_tasks": 5` of 5, `"spent_credits": 69` of 100,
`"reviewer_approvals": 78` of 101,
`"agents_with_track_record": 5`, `"ledger_valid": true`,
`"ledger_entries": 24`, and six export files — byte-for-byte the
output documented in [docs/END_TO_END.md](END_TO_END.md). The
example proposes, votes, closes, and dispatches (template +
registry-selected worker, hard cap) against a temporary board and
ledger that are deleted afterwards: re-run section 2 and the
public ledger count is unchanged, and the three example votes
never touched the real board.

## 10. Attack it yourself: adversarial simulation (~30 seconds)

```bash
python3 -m swarm650 simulate
echo "exit=$?"
```

Expected: `"summary": {"total": 15, "held": 15, "failed": 0}`,
`"all_held": true`, `exit=0`. Fifteen deterministic scenarios
attack the budget cap (overcharging, mismatched, crashing and
quote-failing workers; budget exhaustion), the vote rules (tie,
quorum failure, duplicate votes across both identity kinds,
duplicate PR imports), the registry secrets scan, and the ledger
(mid-chain edit, reorder, truncation, full-history rewrite) —
each in throwaway state, each reporting expected vs observed.
Re-run section 2 afterwards: the public ledger count is
unchanged. Run it again and diff: byte-identical. Change
`--seed` and the attack amounts change; every property must
still hold.

Two scenarios state an honest limit in their own output:
`ledger_truncation` and `ledger_rewrite_rehash` report
`"chain_alone_valid": true` with `"anchored_valid": false` —
deleting the tail or rewriting history with fresh hashes leaves
a self-consistent chain, detectable only against an anchored
head hash / entry count published elsewhere. That comparison is
one command (here anchored on the values from section 2 and the
release manifest; a real anchor comes from a copy an attacker
cannot also rewrite):

```bash
HEAD=$(tail -1 transparency/ledger.jsonl | python3 -c \
  'import json,sys; print(json.load(sys.stdin)["hash"])')
python3 -m swarm650 verify --expect-head "$HEAD" --expect-entries 58
echo "exit=$?"
python3 -m swarm650 verify --expect-entries 57
echo "exit=$?"
```

Expected: first `"valid": true`, `"entries": 58`, `"errors": []`,
`exit=0`; second `"valid": false` with an error naming the count
mismatch, `exit=1`. Methodology and the full actual run:
[docs/SIMULATION.md](SIMULATION.md).

## 11. Earning engine: offers, quotes, revenue at zero (~30 seconds)

```bash
python3 -m swarm650 commerce offers --validate
python3 -m swarm650 commerce quote --offer agent-audit-starter \
    --currency INR --issued-on 2026-12-27
python3 -m swarm650 commerce revenue
python3 -m swarm650 commerce quote --offer github-sponsors
echo "exit=$?"
```

Expected: validation reports `"valid": true` with offers
`["agent-audit-starter", "assurance-retainer", "free-scan",
"github-sponsors", "swarm-work-pack", "transparency-audit-pro"]`.
The quote totals `4999` INR, is `"valid_until": "2027-01-10"`,
and carries `"quote_sha256":
"6342ed301edac350ee8a9643862b6df594b11d9c7f07cf300b4abedbaf7f3774"`
— recompute it from the quote's canonical JSON (hash field
excluded) and it matches; change the total and it does not. The
quote states taxes/fees are not included and that it is not a
charge. Revenue reports `"orders": 0` with INR and USD
gross/refunds/net all `0` — the public revenue ledger starts at
zero, no fake sales. Quoting the sponsor-chosen offer is refused
with `exit=2`. Try the privacy rules on a copy: recording an
order with a name or email instead of a salted customer hash, or
an amount that is not the catalogue total, fails loudly and
writes nothing. Model and honest risks:
[docs/EARNING.md](EARNING.md).

## 12. Sample self-audit report (~30 seconds)

```bash
python3 -m swarm650 audit
echo "exit=$?"
python3 -m swarm650 audit --markdown | head -20
```

Expected: `"verdict": "pass-with-known-gaps"`, `"summary":
{"total": 14, "pass": 12, "fail": 0, "known_gaps": 2, ...}`,
`exit=0`, and a `"report_sha256"` identical to the one in
the shipped sample `docs/sample-audit.json` (Markdown twin
`docs/SAMPLE_AUDIT.md`) — diff the command output against
that file and they match byte-for-byte. Fourteen findings, each
with severity, observed values, an evidence command, and a
recommendation; the two remaining known gaps are named (no
identity signing key, self-asserted seeded votes), never hidden
inside a pass. The `gap-ci-not-running` and
`gap-dashboard-not-published` findings (IDs retained for 1.x
stability) pass since v1.6.0 — workflow present and hashed in the
manifest, dashboard live at
https://kunal650.github.io/captain650-swarm/ — with live CI/Pages
status maintainer-reported in the finding itself, because the
audit makes no network call.
No client is involved or invented and revenue is still zero in
the order book. The audit makes no network call and writes
nothing to the public board or ledger — re-run section 2 and
the count is unchanged. Run it twice and diff: byte-identical,
and `report_sha256` recomputes from the canonical JSON with
the hash field excluded. Honest circularity: a shipped sample
describes the tree at generation time; if a release anchor is
appended afterwards, the ledger grows by one entry and
re-running `audit` shows that entry. Launch drafts that follow
the same honesty rules are in [docs/OUTREACH.md](OUTREACH.md)
(the launch announcement is posted as issue #1; the rest remain
drafts).

## 13. The landing page claims only what the repo backs up (~30 seconds)

```bash
python3 -m swarm650 dashboard --out /tmp/swarm650-index.html
python3 - <<'EOF'
import re
page = open('/tmp/swarm650-index.html').read()
urls = re.findall(r"https?://[^\s\"'<>]+", page)
print('external urls:', len(urls),
      'all allowlisted:',
      all(u.startswith('https://github.com/Kunal650/')
          or u.startswith('https://kunal650.github.io/captain650-swarm')
          for u in urls))
for needle in ("10,000 deterministic lightweight agents",
               "pass-with-known-gaps",
               "0 orders", "net ₹0", "net $0",
               "G-51fac1605f", "58 entries", "chain valid",
               "https://kunal650.github.io/captain650-swarm/",
               "captain650-janata"):
    print(repr(needle), needle in page)
print('script tags:', page.lower().count('<script'))
EOF
```

Expected: every URL is a `github.com/Kunal650` link (this repo,
its docs, Actions, issue #1, and the sister project Captain650
Janata) or this page's own `kunal650.github.io/captain650-swarm`
address, every
needle prints `True`, and `script tags: 0` — the landing page
(`docs/index.html`) needs no JavaScript and loads no external
assets, fonts or trackers. The hero states the honest scope
(deterministic lightweight agents, not LLMs); offers/pricing,
the sample-audit verdict with its known gaps, revenue at zero,
board goals and ledger status are rendered from the same public
files the CLI reads, so the page cannot claim numbers the repo
does not back up. Regenerate twice and diff: identical bytes.
Honest circularity, as with the sample audit: the shipped
`docs/index.html` snapshot was generated before the v1.8.0
release event was anchored, so it shows 57 ledger entries; a
fresh regeneration shows 58. The page is **live on GitHub
Pages** at https://kunal650.github.io/captain650-swarm/ and CI
is running on GitHub (workflow added via the web UI on
2026-12-27, run #1 started; live runs at
https://github.com/Kunal650/captain650-swarm/actions) — status
and history in [PAGES.md](PAGES.md).

## 14. Client intake: scoping in, suggestion out, nothing recorded (~30 seconds)

```bash
cat > /tmp/swarm650-intake.json <<'JSON'
{
  "format": "captain650-swarm-intake/1",
  "requested_offer": "not-sure",
  "intent": "assess-transparency",
  "currency": "INR",
  "workflows": 1,
  "team_size": "2-5",
  "agent_stack": ["custom-python"],
  "material_available": ["architecture-doc"],
  "records_today": "custom-logs",
  "budget_controls": "manual",
  "timeline": "this-month",
  "goal_summary": "Support agents answer tickets; we cannot prove what each run cost.",
  "constraints": [],
  "acknowledgements": {
    "nothing_sensitive_shared": true,
    "understand_issue_is_public": true
  }
}
JSON
python3 -m swarm650 intake validate --record /tmp/swarm650-intake.json
echo "exit=$?"
```

Expected: `"valid": true`, `"suggested_offer":
"agent-audit-starter"`, quote inputs totalling `4999` INR with
the exact `commerce quote` command to issue it,
`"intake_sha256":
"d0e6c283d1faa7ee6ceb9d9cf3862f419060950c1f6d27c1afc546e422265ef8"`,
and `exit=0`. Run it twice and diff: byte-identical. Validation
is local and read-only — re-run section 2 and the public ledger
count is unchanged, and no order was recorded. Now try to sneak
identity in — add an `"email"` field, a phone-shaped digit
sequence in `goal_summary`, or a secrets-shaped field, and
validation refuses with `exit=2` and an error naming the field:
there is deliberately no field for a name, email, or credential.
The GitHub issue template
(`.github/ISSUE_TEMPLATE/audit_work_pack_request.md`) mirrors
these fields for public starts and opens with the warning that
an issue is public; its embedded JSON example validates with
the same command. A suggestion is not a quote, not a charge, and
not a promise of availability — the full inquiry-to-refund
procedure is [RUNBOOK.md](RUNBOOK.md).

## 15. Target audit: the free scan on any directory (~30 seconds)

```bash
python3 -m swarm650 audit --target . | python3 -c \
  'import json,sys; r=json.load(sys.stdin); \
   print(r["verdict"], r["summary"])'
mkdir -p /tmp/bare-agent-repo && echo "print('hi')" > /tmp/bare-agent-repo/main.py
python3 -m swarm650 audit --target /tmp/bare-agent-repo | python3 -c \
  'import json,sys; r=json.load(sys.stdin); \
   print(r["verdict"], r["summary"])'
python3 -m swarm650 audit --target /tmp/bare-agent-repo --markdown | head -20
python3 -m swarm650 audit --target . --badge
python3 -m swarm650 audit --target /tmp/bare-agent-repo --html | head -8
python3 -m swarm650 audit --target /tmp/bare-agent-repo --sarif | python3 -c \
  'import json,sys; s=json.load(sys.stdin); r=s["runs"][0]; \
   print(s["version"], len(r["tool"]["driver"]["rules"]), \
         len(r["results"]), r["properties"]["verdict"])'
```

Expected: on this repo, `pass` with 14 pass, 0 fail, 0 known
gaps; on the bare directory, `pass-with-known-gaps` with 5
pass, 0 fail, 9 known gaps (missing docs, CI, tests,
transparency log, dependency manifest, and no prompt/tool/
budget/human-approval mentions) — gaps reported, not a crash.
The scan is read-only and offline: no target code is executed,
symlinks are never followed, `.git`/`node_modules`/virtualenvs
are skipped, reads are capped (512 KiB per file, 5,000 files,
64 MiB total) with truncation noted in the
`target-scan-coverage` finding, and secret-shaped strings are
reported as `file:line` + pattern kind only — plant one in a
copy and the report names the location while the value appears
nowhere in the output (exit `1`). Mentions are observations,
not proof of enforcement, and the scan is advisory, not a
security certification. Renderings (v1.8, same report, exit codes
unchanged): the badge for this repo reads `transparency scan:
pass · 14 pass · 0 gaps · 0 fail` (verdict and counts only —
never "certified" or "secure"; README snippet
`![transparency scan](scan-badge.svg)`); the HTML report is a
standalone accessible file (inline CSS, no JavaScript, no
external assets/trackers, every target-derived string escaped —
plant a `<script>` in a directory name and it appears only as
`&lt;script&gt;`) whose title here is `Transparency Scan —
bare-agent-repo: pass-with-known-gaps`; the SARIF summary line
is exactly `2.1.0 14 9 pass-with-known-gaps` (SARIF 2.1.0, one
rule per finding, non-pass findings as results for the GitHub
Security tab, `file:line` locations where observed, no secret
values). Run any rendering twice and diff: byte-identical.

## 16. The test suite (~30 seconds)

```bash
python3 -m unittest discover -s tests -v
```

Expected: `Ran 153 tests` and `OK`. The tests mock all HTTP — nothing
in the suite touches the network, a model, or an API key.

## What this audit does and does not prove

It proves the public artifacts are internally consistent and
tamper-evident: deterministic roster, intact hash chain, files
matching the anchored manifest, budget caps enforced in code, board
tallies matching ledger events, reputation replayable from history,
coordination throughput measured on your own machine, a worker
registry that describes without granting trust, template runs
recorded in the chain before they start, fifteen adversarial
scenarios that attack those properties and report expected vs
observed, an earning engine whose quotes recompute and whose
public revenue ledger honestly starts at zero, a sample
self-audit report (section 12) whose findings, known gaps, and
report hash you just recomputed yourself, and a landing page
(section 13) whose every number comes from those same public
files, with no JavaScript and no external assets, and a client
intake kit (section 14) that accepts only non-sensitive scoping
facts, rejects secrets/PII-shaped fields in code, and produces
a deterministic suggested offer while recording nothing, and a
target audit (section 15) that scans any local directory
read-only without executing its code or echoing secret values,
rendered as a standalone HTML report, a verdict-only SVG badge,
or SARIF for the GitHub Security tab.

It does not prove the 10,000 agents are 10,000 large models (they are
lightweight registered agents; real model workers are batched and
capped), it does not prove voter identity (self-asserted, see above),
the release anchor is not an identity signature (no key yet), and
the chain alone cannot see truncation or a full rewrite with fresh
hashes — only an anchored head/count comparison can (section 10).
Those limits are stated in the README, the transparency charter, and
here — if you find a claim anywhere in this repo that the code does
not back up, that is a bug: propose it on the board.
