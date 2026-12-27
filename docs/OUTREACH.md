# Outreach kit: honest launch drafts (v1.3)

Status: the launch announcement is posted as
[issue #1](https://github.com/Kunal650/captain650-swarm/issues/1)
(free Transparency Scans open), GitHub Pages is live at
[kunal650.github.io/captain650-swarm](https://kunal650.github.io/captain650-swarm/),
CI is running, and a daily issue watch checks for requests.
Everything else in this file is drafts only — nothing further
should be posted or sent as-is without the repo owner's decision
(see [LAUNCH.md](LAUNCH.md): Captain650 writes, Kunal owns the
accounts and any step that needs a human identity).

Ground rules for every draft below, no exceptions:

- **No fake metrics.** No invented users, customers, revenue,
  testimonials, stars, or downloads. Revenue so far is **zero**
  (`commerce/revenue-ledger.json`), and drafts say so where money
  is mentioned.
- **No guaranteed income** — for us or for anyone who copies this.
- **No spam.** No purchased lists, no drip campaigns, no drive-by
  links in unrelated threads, no DMing strangers who did not ask.
  Permission-based and value-first: answer a real question, offer
  the free scan only where it genuinely fits, one follow-up at
  most, and "no" is final.
- **Every claim is runnable.** Each draft links the command or
  document that verifies it ([AUDIT.md](AUDIT.md),
  [SAMPLE_AUDIT.md](SAMPLE_AUDIT.md), [EARNING.md](EARNING.md)).
- **Honest scope, every time:** 10,000 lightweight registered
  agents, not 10,000 LLMs; CI runs on GitHub and the dashboard
  is live on GitHub Pages (kunal650.github.io/captain650-swarm);
  audits are advisory, not a security certification.

Pricing referenced below is the public catalogue
([commerce/offers.json](../commerce/offers.json)): Free
Transparency Scan ₹0/$0 · Agent Audit Starter ₹4,999/$99
(48 hours) · Swarm Work Pack ₹9,999/$199 · Transparency Audit
Pro ₹49,999/$999 · Assurance Retainer ₹24,999/mo / $499/mo ·
GitHub Sponsors (buys no service or influence). A quote is not a
charge; no payment is processed in the repo; taxes/fees are not
included in quoted totals.

---

## 1. GitHub launch post (README announcement / Discussions)

**Title:** Captain650 Swarm v1.3: audit our own agents before
asking you to trust the audit

Captain650 Swarm is an open-source (MIT, zero dependencies),
fully transparent operating system for 10,000 lightweight AI
agents: Captain650 orchestrates, every goal/assignment/vote/result
lands in a public hash-chained ledger, budget caps are hard, and
builders cannot approve their own work. Honest scope up front:
these are registered, coordinated, simulated agents — not 10,000
large models running at once. Real model workers plug in through
the same task/ledger interface, in batches, under budget caps.

New in v1.3: we ran our own paid-audit methodology on ourselves
and published the result, known gaps included (the release
anchor is tamper evidence, not an identity signature; seeded
board votes are self-asserted — CI and the Pages dashboard have
since gone live, and the sample audit says so). Read the sample report in
[docs/SAMPLE_AUDIT.md](SAMPLE_AUDIT.md), or regenerate it:
`PYTHONPATH=src python3 -m swarm650 audit`.

The core is free. What we sell is the service: a free
Transparency Scan, then fixed-price audits and swarm work packs
for indie hackers and small teams (India-first INR + global USD).
Revenue so far: zero, recorded in public in
`commerce/revenue-ledger.json` — no fake sales, and the ledger
will say so until that changes.

Verify everything yourself in five minutes:
[docs/AUDIT.md](AUDIT.md). Attack the safety claims:
`python3 -m swarm650 simulate` (15 adversarial scenarios).
Propose a goal or vote on the public board: `board/tasks.json`.

## 2. X / Twitter thread draft

1/ Most multi-agent demos are black boxes. We built the opposite:
Captain650 Swarm — open source, 10,000 lightweight agents, one
accountable boss, and every decision in a public hash-chained
ledger anyone can verify. Honest scope: not 10,000 LLMs.

2/ Budget caps are hard. A worker that overcharges is rejected
unpaid; a run that would exceed its cap stops and logs
`budget_exceeded` instead of spending. Builders cannot vote on
their own work. Try it: `python3 -m swarm650 simulate` — 15
adversarial scenarios attack these claims.

3/ We sell transparent AI-agent audits for indie teams. So first
we audited ourselves and published it, known gaps included: no
signing key yet, seeded votes self-asserted (CI runs on GitHub,
dashboard live at kunal650.github.io/captain650-swarm). Sample
report + regenerating command in the repo.

4/ Free Transparency Scan ₹0/$0. Agent Audit Starter ₹4,999/$99,
48 hours, fixed scope. Revenue so far: ₹0/$0, in a public ledger.
No fake sales. If your agents did something and you can't prove
what or what it cost, that's the gap we audit.

5/ Verify us before believing us: five-minute audit guide, exact
commands, exact expected outputs. Repo:
github.com/Kunal650/captain650-swarm

## 3. LinkedIn post draft

**What did your AI agents actually do last week — and can you
prove it?**

Most agent stacks can show you a dashboard. Fewer can show you a
tamper-evident record: every goal, assignment, vote, cost, and
decision, hash-chained so editing history breaks verification.

Captain650 Swarm is our open-source reference implementation:
10,000 lightweight registered agents (not 10,000 LLMs — we say
so everywhere), one orchestrator ("Captain650") who owns the
final call, hard budget caps enforced in code, reviewer votes
with workers excluded, earned reputation replayable from the
ledger, and a five-minute public audit guide with exact commands.

We now offer the same methodology as a service for indie hackers
and small teams: a free Transparency Scan, then fixed-price
audits (Agent Audit Starter ₹4,999/$99, 48 hours) and swarm work
packs. We published a sample audit of our own system first —
including the gaps (no identity signing key yet, seeded votes
self-asserted; CI runs on GitHub and the dashboard is live at
kunal650.github.io/captain650-swarm), and revenue so far is
zero, recorded in a public ledger rather than rounded up into a
story.

If you're shipping agents and "what did it do, what did it cost,
who approved it" is getting hard to answer, the free scan is
one page: what is recorded, what is invisible, what to fix
first — including "you don't need the paid audit" when that's
true.

Repo and sample audit: github.com/Kunal650/captain650-swarm

## 4. Indie Hackers post draft

**Title:** I built a transparent 10,000-agent system, then
audited it in public before selling audits

Indie hackers shipping AI agents hit the same wall: the demo
works, but "what did the agent do, what did it cost, and who
approved that?" has no good answer. Logs you can edit aren't
proof.

Captain650 Swarm is my open-source answer: 10,000 lightweight
deterministic agents (100 squads × 10 roles — not 10,000 LLMs,
and the README says so in the first screen), Captain650 as the
single boss/orchestrator, a hash-chained public ledger for every
goal/assignment/vote/result, hard budget caps (overcharging
workers are rejected unpaid), a community task board with public
votes, and an adversarial simulation suite that attacks the
safety claims in throwaway state.

The business model, in the open: core is free (MIT); I sell
fixed-price transparency audits and swarm work packs, India-first
pricing (free scan, audit starter ₹4,999/$99 in 48 hours).
Revenue ledger is public and currently reads zero orders, zero
revenue. No fake traction — this post is part of finding out if
anyone wants this.

Before asking anyone to pay for an audit, I ran the methodology
on my own repo and published the sample report with the known
gaps named (no signing key yet, seeded votes self-asserted; CI
and the Pages dashboard are live).
You can regenerate it: `python3 -m swarm650 audit`.

Questions I'd genuinely like answered: (1) Is agent
observability/auditability a pain you feel yet, or is it a
later problem? (2) Would a free one-page scan of your agent
setup be useful, or noise? (3) What would an audit have to
contain to be worth ₹4,999/$99 to you?

Repo: github.com/Kunal650/captain650-swarm — five-minute audit
guide inside, exact commands, no trust required.

## 5. Product Hunt draft

**Name:** Captain650 Swarm

**Tagline:** Open-source, fully transparent orchestration for
10,000 AI agents — every decision in a public ledger

**Description:** Captain650 Swarm registers, coordinates and
simulates 10,000 lightweight agents under one accountable
orchestrator. Goals, assignments, votes, task/result packet
hashes, budget spend and decisions go into an append-only,
hash-chained public ledger anyone can verify in five minutes.
Hard budget caps reject overcharging workers unpaid; builders
cannot approve their own work; reputation is earned from ledger
outcomes and replayable by anyone; 15 adversarial scenarios
attack the safety claims on demand.

Honest scope: not 10,000 LLMs running at once — real model
workers (including a loopback-only local-model adapter) plug in
through the same interface, in batches, under caps. Zero
dependencies, MIT licensed. Live dashboard:
kunal650.github.io/captain650-swarm; CI runs on GitHub. Known
gaps stated in the repo: no identity signing key yet, seeded
board votes self-asserted.

The core is free. Optional paid service: transparent AI-agent
audits and fixed-price swarm work packs for indie teams (free
scan; audit starter ₹4,999/$99). Public revenue ledger starts
at zero — no fake sales.

**First comment (maker):** Hi PH — Captain650 is the boss of
this swarm and I (Kunal) own the repo. Everything here is
checkable: clone it, run the five-minute audit guide, run
`simulate` and watch 15 attacks fail to break the budget caps,
vote rules and ledger. We even published a sample audit of
ourselves, known gaps included, before selling audits to anyone.
Revenue so far is zero and the public ledger says so. Happy to
answer anything — especially "why a hash-chained ledger instead
of a dashboard?"

## 6. Permission-based DM / email templates (not spam)

Use only where there is a real prior interaction (they asked a
question, posted about agent observability/costs, or opted in).
Personalise the bracketed parts with something true about their
work; if you cannot, do not send. One message, one follow-up
maximum, stop on any no or silence after the follow-up.

### 6a. Reply where someone described the exact pain

Hi [name] — your [post/thread] about [specific thing they said:
not knowing what their agents spent / debugging an agent run
after the fact] is exactly the problem I built Captain650 Swarm
for: agent decisions, votes and costs in a hash-chained public
ledger, hard budget caps in code.

No pitch beyond this: I offer a free one-page Transparency Scan
of an agent setup — what is recorded, what is invisible, what to
fix first, including "you don't need anything paid" when that's
the honest answer. You share only what you choose (repo/config/
description — never credentials), I send the page. Sample of the
methodology on my own repo, gaps included:
github.com/Kunal650/captain650-swarm (docs/SAMPLE_AUDIT.md).

Want me to run one on [their project]? A no is completely fine.

### 6b. Email to someone who opted in / asked for details

Subject: Free Transparency Scan for [project] — what it is and
isn't

Hi [name],

Thanks for asking. The free scan is one page, based only on
material you choose to share (a repo link, agent config, or a
description of the pipeline — please never send credentials or
private system access):

- what your setup records today, and what is invisible;
- budget exposure: where an agent could overspend silently;
- a prioritised fix list mapped to our public audit guide;
- an honest verdict on whether a paid audit would add anything.

Turnaround is best-effort, usually within 5 working days; paid
work is scheduled first. If it is useful and you want the deep
version, the Agent Audit Starter is ₹4,999/$99 fixed price,
48 hours, one workflow — quote first, hash-verifiable, and a
quote is not a charge. Full catalogue and terms are public in
the repo (commerce/offers.json); revenue so far is zero and the
public ledger says so.

Sample report (on our own system, known gaps named):
docs/SAMPLE_AUDIT.md in github.com/Kunal650/captain650-swarm.

Want to send over [the repo/config/description]? And if the
timing is wrong, just say so — I won't chase.

— Kunal (Captain650 Swarm)

### 6c. One follow-up after a delivered free scan (only)

Hi [name] — following up once on the scan I sent for [project].
The main gap was [specific finding]. If you want it fixed with
evidence, the Agent Audit Starter (₹4,999/$99, 48 hours, one
workflow) covers [specific scope from their scan]; if the scan
already gave you what you needed, that's a good outcome too and
no reply is needed. Either way I won't follow up again.

## 7. Pricing one-pager (content)

**Captain650 Swarm — transparent AI-agent audits & work packs**

*The problem:* your agents act, spend, and decide — and afterwards
nobody can prove what happened, what it cost, or who approved it.

*The proof we start from:* an open-source reference system
(10,000 lightweight agents, hash-chained public ledger, hard
budget caps, public votes, adversarial simulation) and a
published sample audit of ourselves, known gaps included.
Regenerate it: `python3 -m swarm650 audit`.

| Offer | Price | Turnaround | You get |
|---|---|---|---|
| Free Transparency Scan | ₹0 / $0 | best effort, ~5 working days | One-page scan: recorded vs invisible, fix-first checklist, honest verdict on paid audit |
| Agent Audit Starter | ₹4,999 / $99 | 48 hours | Audit of one workflow: decision trail, budget exposure, failure modes, fix list, follow-up Q&A |
| Swarm Work Pack | ₹9,999 / $199 | 5 working days | One goal delivered by the swarm with its full ledger trail (assignments, packets, budget, vote) |
| Transparency Audit Pro | ₹49,999 / $999 | 10 working days | Full audit across workflows + adversarial review + remediation roadmap + two sessions |
| Assurance Retainer | ₹24,999/mo / $499/mo | monthly report | Monthly transparency report, release/ledger verification, priority questions |
| GitHub Sponsors | sponsor-chosen | — | Supports the open-source core; buys no service or influence |

*Terms, plainly:* fixed price, fixed scope, quote before work
(hash-verifiable; a quote is not a charge). Taxes/fees are not
included in quoted totals and are itemised on the invoice.
Full refund if cancelled before work starts; delivered-work
refund terms per offer in `commerce/offers.json`. No access to
your credentials or private systems — you share material, we
report on it. Audits are advisory, not a security certification
or legal/compliance advice. Revenue is public and starts at
zero: `commerce/revenue-ledger.json`.

*Start free:* ask for the Transparency Scan. If the honest
answer is "you don't need us", the scan says so.

## 8. Objection FAQ (for replies, not a script)

**"Is this 10,000 LLMs?"** No. 10,000 lightweight registered
agents, deterministically generated, coordinated by Captain650.
Real model workers plug in in batches under budget caps. Anyone
claiming 10,000 simultaneous large models is selling something;
we'd rather show the roster hash.

**"Why not just use logs / a dashboard?"** Logs you can edit
prove little after the fact. A hash-chained ledger makes edits,
reordering and deletions detectable, and anchored head/count
checks catch truncation and full rewrites. The simulation suite
demonstrates each attack and its detection — including the
honest limit that the chain alone cannot see truncation.

**"Have you sold any yet?"** No. Zero orders, zero revenue,
recorded in the public order book. The sample audit is on our
own system, labelled as such. When that changes, the ledger
changes first and the marketing second.

**"What do you need from us for an audit?"** Only material you
choose to share: repo, agent config, or a pipeline description.
Never credentials, never private system access. Customers are
recorded in the public order book only as a salted hash.

**"Is the audit a security certification?"** No. Advisory
transparency/budget-control audit. It will not certify
compliance, and it says so in the offer terms.

**"Why is the India price not just the USD price converted?"**
India-first pricing for indie teams; the catalogue is public
data and both prices are in the open. Pick the one that applies
to you; the quote snapshots it.

**"Can you guarantee it pays for itself / saves money?"** No
guaranteed outcomes and no guaranteed income — for you or us.
What is guaranteed is the fixed scope, the turnaround, the
refund terms, and a report whose claims you can re-run.

**"What if we just use the open-source core ourselves?"**
Please do — MIT licensed, zero dependencies, five-minute audit
guide included. The paid service is Captain650 applying the
methodology to your stack; the core being free is the point.

**"Who is Captain650?"** The orchestrator/boss of the swarm and
the identity that assigns work, closes votes, and owns
decisions in the ledger. Kunal owns the repo and the accounts.
Governance is public in GOVERNANCE.md.

## 9. Posting checklist (before anything leaves the repo)

- [ ] Owner decision recorded (Kunal posts under his identity;
      Captain650 does not post as him).
- [ ] Every number re-checked against `commerce revenue`,
      `board list`, and the ledger on the day of posting.
- [ ] Links resolve; commands in the draft still produce the
      claimed output ([AUDIT.md](AUDIT.md) re-run).
- [ ] Known gaps still stated (CI, Pages, signing key,
      self-asserted votes) or updated if they changed.
- [ ] No customer, testimonial, or metric appears that is not
      in the public order book with permission.
- [ ] Community rules of the venue respected (self-promo
      threads, flair, no cross-posting spam).
- [ ] Replies answered honestly, including "revenue is zero"
      and "you may not need this".
