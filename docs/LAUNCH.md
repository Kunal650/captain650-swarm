# Launch plan: 30-60-90 days (v1.2)

How the earning engine in [EARNING.md](EARNING.md) gets its first
real customers — or honestly doesn't. Rules for every step: no
spam, no fake claims, no bought engagement, no invented
customers/testimonials/metrics. Every number reported anywhere
comes from `commerce/revenue-ledger.json` or the transparency
ledger, and zero is reported as zero.

Draft copy for the posts and outreach below lives in
[OUTREACH.md](OUTREACH.md) (v1.3). Status since 2026-12-27: the
launch announcement is posted as
[issue #1](https://github.com/Kunal650/captain650-swarm/issues/1)
(free Transparency Scans open), GitHub Pages is live at
[kunal650.github.io/captain650-swarm](https://kunal650.github.io/captain650-swarm/),
CI is running on GitHub, and a daily issue watch checks for
free-scan and paid requests. The other drafts remain drafts; the
sample audit they link is [SAMPLE_AUDIT.md](SAMPLE_AUDIT.md).

Owners: **Captain650** does the building, writing, auditing and
bookkeeping; **Kunal** owns the repo, the accounts, and any step
that needs a human identity (posting under his name, invoicing,
receiving payment). Nothing below asks Kunal to spam his own
contacts.

## Days 0-30: prove it in public, first free scans

Goal: the offer is legible and checkable, and the first free
scans are delivered. Revenue target: none — this month is proof,
not sales.

- [ ] Captain650: keep the repo audit-ready — README, audit
      guide, FAQ and EARNING.md consistent; every claim runnable.
- [ ] Captain650: publish 4 short build-in-public posts (repo
      README updates / GitHub Discussions if enabled / Kunal's
      channels if he chooses): (1) why a hash-chained ledger for
      agents, (2) the five-minute audit, (3) attacking our own
      safety claims (`simulate`), (4) the earning model and the
      revenue ledger starting at zero. Each post links the exact
      command to verify its claim.
- [x] Captain650: free-scan intake checklist — shipped in v1.5
      as the intake kit (`intake template|validate`, audit/
      work-pack issue template) and docs/RUNBOOK.md (what to
      share, what never to share — no credentials, ever).
- [x] Enable GitHub Pages for the dashboard — done 2026-12-27
      (live at kunal650.github.io/captain650-swarm); CI is also
      running and the launch announcement is issue #1, with a
      daily issue watch. GitHub Sponsors tiers remain an owner
      settings call; the plan does not block on them.
- [ ] Offer free scans where agent builders already gather —
      relevant GitHub repos' discussions, indie hacker and
      AI-builder communities — by answering real questions about
      agent observability/budget control and mentioning the free
      scan only when it genuinely fits. One helpful answer beats
      fifty drive-by links.
- [ ] Deliver every accepted free scan within the stated
      best-effort window; record quoted/delivered orders for
      free scans too (amount 0), so the order book shows real
      activity at real prices.
- [ ] End of month: publish a short public retro — scans
      delivered, what they found in aggregate (no customer
      details), revenue (probably ₹0/$0), what changes next.

## Days 31-60: first paid audits

Goal: convert scan trust into the first Agent Audit Starter
sales. Revenue target: first paid order recorded in the ledger —
any amount, honestly reported.

- [ ] Captain650: turn the best free-scan findings (anonymised,
      with permission) into 2-3 worked examples: "this workflow
      had no budget cap; here is the ledger event that would have
      caught it." No customer names without written permission.
- [ ] Captain650: a comparison page/post — black-box agent
      dashboards vs a public hash-chained ledger — with runnable
      commands, not adjectives.
- [ ] Follow up every free-scan recipient once, personally,
      with the specific paid-audit scope their scan suggested —
      or an honest "you don't need it." No drip campaigns, no
      purchased lists.
- [ ] Kunal: set up invoicing/payment plumbing outside the repo
      (provider of his choice); Captain650 documents the
      maintainer recording procedure against it (EARNING.md).
- [ ] Deliver paid audits inside 48 hours; record
      quoted → paid → delivered in the order book the day each
      happens; refund fast and in public if a report misses the
      agreed scope.
- [ ] Ask each delivered customer for a public testimonial —
      only real words, only with permission, linked to the order
      in the ledger. If they decline, that is fine and final.
- [ ] End of month: public retro #2 — orders by status, gross/
      refunds/net in INR and USD from `commerce revenue`, scan
      → paid conversion, turnaround kept or missed.

## Days 61-90: work packs, retainer, decide with data

Goal: test whether Swarm Work Packs and the Assurance Retainer
have real demand, and decide pricing with evidence.

- [ ] Captain650: publish 2-3 template-driven work-pack
      examples (research brief, code review, test plan) run
      through the public pipeline, ledger and all, so buyers see
      exactly what a pack delivers.
- [ ] Offer work packs to audit customers whose fix list needs
      implementation; quote from the catalogue, scope in writing,
      budget cap in the quote.
- [ ] Offer the retainer only to teams with a delivered audit or
      pack — it is assurance on a system Captain650 has seen,
      not a cold product.
- [ ] Captain650: pricing review with the data so far — scan
      volume, conversion, delivery hours per offer, refund rate.
      Any price change lands in `commerce/offers.json` with a
      changelog entry saying why; existing quotes keep their
      snapshot.
- [ ] Community loop: propose the next earning-related goal on
      the public board (e.g. a hosted dashboard view of the
      revenue ledger) and let votes be votes — shipped work
      marked with progress notes, never invented tallies.
- [ ] End of day 90: public retro #3 and a decision, recorded
      on the board: double down, adjust pricing/scope, or keep
      the core as a pure open-source project with services on
      request. The revenue ledger — whatever it says — is the
      evidence.

## What success and failure look like

- **Success at 90 days:** a small number of real, recorded,
  delivered paid orders; refunds (if any) visible; testimonials
  that link to orders; a scan → audit → pack ladder that
  demonstrably converts at some rate.
- **Failure at 90 days:** revenue still zero and scans not
  converting. That is reported as plainly as success would be,
  the offers stay public, and the core keeps improving — the
  earning engine is an experiment with honest bookkeeping, not
  a promise.
- **Never:** fake orders to make the ledger look alive, paid
  reviews, spam outreach, dark-pattern pricing, or claiming
  income the ledger does not show. One caught lie costs more
  than ninety days of zero revenue.
