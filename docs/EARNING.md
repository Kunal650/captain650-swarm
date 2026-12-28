# Earning engine: how Captain650 Swarm makes money (v1.2)

The open-source core is free (MIT, no hidden paid tier of the
code). What is sold is Captain650's **service**: affordable,
transparent AI-agent audits and fixed-price swarm work packs for
indie hackers and small teams — the people already shipping agents
who cannot yet answer "what did my agents actually do, and what
did it cost?" India-first pricing in INR, a global USD price
alongside, and every rupee/dollar of revenue in a public ledger
that starts at zero.

This is a plan with bookkeeping attached, not a promise of income.
See "Honest risks" below before believing any of it.

## The offers

Source of truth: [`commerce/offers.json`](../commerce/offers.json)
(validated by `python3 -m swarm650 commerce offers --validate`).
Each entry carries deliverables, limits, turnaround, and
refund/cancellation terms in the file itself.

| Offer | INR | USD | Turnaround |
|---|---|---|---|
| Free Transparency Scan (`free-scan`) | ₹0 | $0 | best effort, usually within 5 working days |
| Agent Audit Starter (`agent-audit-starter`) | ₹4,999 | $99 | 48 hours |
| Swarm Work Pack (`swarm-work-pack`) | ₹9,999 | $199 | 5 working days |
| Transparency Audit Pro (`transparency-audit-pro`) | ₹49,999 | $999 | 10 working days |
| Assurance Retainer (`assurance-retainer`) | ₹24,999/mo | $499/mo | monthly report |
| GitHub Sponsors (`github-sponsors`) | sponsor-chosen | sponsor-chosen | n/a |

Why this shape:

- **Free scan first.** Trust is the product; a free, honest
  one-page scan (including "you don't need the paid audit" when
  that's true) is the cheapest credible proof.
- **Fixed price, fixed scope.** Indie teams fear open-ended
  consulting bills more than they fear a ₹4,999 invoice. The
  budget-cap discipline this repo enforces in code is the same
  discipline the pricing promises in words.
- **The audit sells the system.** Every audit deliverable maps
  findings to mechanisms that already exist in this repo (ledger,
  budget caps, verified votes, release anchors), so the free core
  is the reference implementation and the paid work is applying
  it to someone else's stack.
- **Retainer last.** Recurring assurance only makes sense once
  audits have customers; it is priced and documented now so the
  ladder is public, not because anyone is on it. Nobody is.
- **Sponsors buy nothing.** No service, no roadmap influence.
  The board and Captain650 decide in public, sponsor or not.

## Quotes are documents, not charges

```bash
PYTHONPATH=src python3 -m swarm650 commerce quote \
    --offer agent-audit-starter --currency INR
```

A quote snapshots the offer's price, deliverables, limits and
terms, states its 14-day validity window, and carries
`quote_sha256` — the SHA-256 of its canonical JSON — so anyone
can recompute it and prove the quote was not altered after the
fact. Taxes and payment-provider fees are **not** included in the
quoted total and no rate is invented here; if they apply, they
are itemised on the actual invoice before payment.

**No payment is processed by this project.** There is no
checkout, no card collection, no payment-provider integration in
this repo, and there never will be in the open-source core.
Payment happens outside the repo (invoice / external provider)
after a quote is accepted. A quote is not a charge, not a
contract, and not a guarantee of availability.

## Public revenue, starting at zero

[`commerce/revenue-ledger.json`](../commerce/revenue-ledger.json)
is the public order book. At v1.2 it contains **zero orders and
zero revenue**, and says so in the file. That is the honest
starting point: no fake sales, no invented customers, no
testimonials that did not happen.

```bash
PYTHONPATH=src python3 -m swarm650 commerce revenue
PYTHONPATH=src python3 -m swarm650 commerce orders list
```

Order lifecycle: `quoted → paid → delivered`, with `refunded`
after `paid`/`delivered` and `cancelled` only from `quoted`.
Revenue is computed from the book: gross counts paid, delivered
and since-refunded orders; net subtracts refunds; quoted and
cancelled orders are never revenue.

Privacy is enforced in code, not promised in prose:

- A customer is recorded **only** as `customer_hash`, a salted
  SHA-256 of their identity. The salt and the identity stay with
  the maintainer, outside the repo. The hash lets the maintainer
  recognise a returning customer and lets anyone check that two
  orders are (or are not) the same customer, without naming them.
- Names, emails, phone numbers, addresses, tax IDs, card/bank
  fields and email-shaped values are **rejected** by validation,
  as are secrets-shaped fields/values (the same scan as the
  worker registry).
- Each order stores the `quote_sha256` it was placed against and
  an amount that must equal the public catalogue total for the
  quantity — a fabricated order has to match the public price
  list and a recomputable quote hash.

### The maintainer procedure for recording payment

Same honesty pattern as verified votes (v0.7): the tool cannot
verify real payment and makes no network call. The verification
is this procedure:

1. Issue the quote (`commerce quote`), send it to the customer.
2. The customer pays by invoice / external provider.
3. The maintainer verifies the receipt **from the provider or
   bank record** — never from a screenshot the customer supplies.
4. Only then record it, with the explicit amount, offer,
   quantity, quote hash and customer hash:

   ```bash
   PYTHONPATH=src python3 -m swarm650 commerce orders record \
       --offer agent-audit-starter --currency INR --amount 4999 \
       --customer-hash <salted-sha256> \
       --quote-sha256 <hash-from-the-quote> --status paid
   ```

5. Deliver, then `commerce orders transition --to delivered`;
   refund the same way, in the open. The dashboard and
   `commerce revenue` pick it up automatically.

A recorded `paid` order that never happened would be a lie in a
public file with a quote hash anyone can recompute — detectable
in principle, and exactly the kind of thing this project's whole
transparency apparatus exists to make embarrassing.

## Honest risks

- **No guaranteed income.** This document describes offers and
  bookkeeping. Whether anyone buys is unknown; the revenue
  ledger at zero is the current, complete truth.
- **The service is Captain650 + Kunal.** Delivery capacity is
  one orchestrator and one repo owner. The fixed scopes and
  turnaround times are sized to that; overselling would break
  the 48-hour promise first, so the free scan is explicitly
  best-effort and paid work is scheduled first.
- **Audits are advisory.** Not a security certification, not
  legal or compliance advice, and no access to customer
  credentials or private systems — customers share material,
  Captain650 reports on it.
- **Pricing is a hypothesis.** ₹4,999/$99 for a 48-hour audit is
  priced for indie teams, not enterprises. If the market says
  otherwise, prices change in `commerce/offers.json` in public,
  with the changelog recording why; existing quotes keep their
  snapshot and hash.
- **Taxes, invoicing, and provider fees are real-world plumbing**
  outside this repo. They are itemised on invoices, never hidden
  in the quote, and never invented by the tooling.
- **Sponsors and retainers may stay at zero.** They are
  documented so the ladder is public, not counted as revenue
  until the ledger says so.

## Where this is going

The sample audit ([SAMPLE_AUDIT.md](SAMPLE_AUDIT.md), generated
by `python3 -m swarm650 audit`) is the methodology run on this
repo itself, known gaps included — sellable proof with no
invented client. The 30-60-90 day launch plan — concrete,
no-spam steps — is in [LAUNCH.md](LAUNCH.md), and the matching
launch drafts are in (the launch announcement is posted as
issue #1; the rest remain drafts)
[OUTREACH.md](OUTREACH.md). Progress is measured the only way this
project measures anything: in public, in the ledger, starting
from zero.

Since v1.7 the free scan runs on the client's own checkout
(`python3 -m swarm650 audit --target DIR`): read-only, offline,
deterministic, secret values never echoed — the one-page scan
is generated from evidence, then read honestly (observations,
not enforcement claims) before delivery. Since v1.8 the scan
delivers as a standalone HTML report, an SVG verdict badge for
the client's README (counts only, no certification claim), and
SARIF 2.1.0 for their GitHub Security tab. Since v1.5 the front
door is formalised: a client intake kit
(`python3 -m swarm650 intake template|validate` — non-sensitive
scoping facts only, secrets/PII-shaped fields rejected in code,
deterministic suggested offer with exact quote inputs, local
only and recording nothing), an audit/work-pack GitHub issue
template with the public-issue warning, and
[RUNBOOK.md](RUNBOOK.md): the full inquiry → free scan → quote →
payment verification → delivery → revenue → refund procedure
with exact commands, per-offer time budgets, and what is never
promised.
