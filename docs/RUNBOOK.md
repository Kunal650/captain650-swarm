# Delivery runbook: inquiry to refund, in the open (v1.5)

How a paid audit or work pack actually moves through Captain650
Swarm, step by step, with the exact commands. The model and
pricing are in [EARNING.md](EARNING.md); the catalogue of record
is [`commerce/offers.json`](../commerce/offers.json); revenue is
public in
[`commerce/revenue-ledger.json`](../commerce/revenue-ledger.json)
and starts at zero. This runbook is the procedure that keeps
those files honest when a real customer appears.

Roles: **Captain650** scopes, audits, builds, and does the
bookkeeping. **Kunal** (repo owner) owns the accounts, invoicing,
and receiving payment — every step that needs a human identity or
a bank. **The customer** shares only material agreed in writing,
never credentials, never customer data.

Golden rules, every step:

- **Scoping facts only in public.** An intake issue is public.
  No secrets, credentials, customer data, contact details, or
  payment details — ever, in any issue, order note, or ledger.
- **Nothing is agreed until scope is confirmed in writing**
  (offer, quantity, material to share, turnaround, price).
- **A quote is not a charge.** No payment is processed by this
  repo and no card data is collected. Payment is by invoice /
  external provider, verified by the maintainer from the
  provider/bank record — never from a customer screenshot.
- **Revenue is recorded, not claimed.** An order exists in the
  public book only when the maintainer records it, at the
  catalogue amount, against a recomputable quote hash, with the
  customer as a salted hash. Zero stays zero until then.

## Step 0 — Inquiry arrives

Two doors, same fields:

1. **GitHub issue** using the *Audit / work-pack request*
   template (`.github/ISSUE_TEMPLATE/audit_work_pack_request.md`).
   It asks only non-sensitive scoping questions and opens with
   the public-issue warning.
2. **Local intake JSON**, validated on the customer's or
   maintainer's machine — nothing leaves the machine:

   ```bash
   PYTHONPATH=src python3 -m swarm650 intake template > intake.json
   # edit intake.json: scoping facts only
   PYTHONPATH=src python3 -m swarm650 intake validate --record intake.json
   ```

   Validation rejects secrets-shaped and PII-shaped fields and
   values (names, emails, phone/card-shaped digit sequences,
   credentials), unknown fields, and missing acknowledgements.
   The summary is deterministic: scoping facts, a suggested
   offer with stated reasons, readiness warnings, and the exact
   `quote_inputs` for step 2. A suggestion is not a quote, not a
   charge, and not a promise of availability.

If an inquiry contains anything sensitive anyway: stop, tell the
sender to delete it and rotate any exposed credential, and do
not copy it anywhere. Editing a public post is not enough.

## Step 1 — Free scan (when suggested or requested)

The Free Transparency Scan (₹0/$0) is the default first step when
there is little to audit yet, and available on request.

1. Confirm scope in writing: one workflow, what material will be
   shared (description or redacted samples — never credentials
   or customer data), best-effort turnaround (usually within 5
   working days; paid work is scheduled first).
2. Record it so the book shows real activity at a real price:

   ```bash
   PYTHONPATH=src python3 -m swarm650 commerce quote \
       --offer free-scan --currency INR
   PYTHONPATH=src python3 -m swarm650 commerce orders record \
       --offer free-scan --currency INR --amount 0 \
       --customer-hash <salted-sha256> \
       --quote-sha256 <hash-from-the-quote> --status quoted
   ```

3. Run the scan on the client's checkout — with their
   permission, on material they choose to share:

   ```bash
   PYTHONPATH=src python3 -m swarm650 audit \
       --target /path/to/client-checkout --markdown
   PYTHONPATH=src python3 -m swarm650 audit \
       --target /path/to/client-checkout --html > scan.html
   PYTHONPATH=src python3 -m swarm650 audit \
       --target /path/to/client-checkout --badge > scan-badge.svg
   PYTHONPATH=src python3 -m swarm650 audit \
       --target /path/to/client-checkout --sarif > scan.sarif
   ```

   Deliverables (v1.8): send the HTML report (standalone,
   accessible, no JavaScript or external assets, target-derived
   strings escaped) or the Markdown; offer the SVG badge for
   their README (`![transparency scan](scan-badge.svg)` — it
   states the verdict and counts only, never "certified" or
   "secure", and is a snapshot to regenerate when the tree
   changes); the SARIF file uploads to their GitHub Security tab
   (`github/codeql-action/upload-sarif`) so non-pass findings
   appear as code-scanning alerts with `file:line` locations.

   The target audit (v1.7) is read-only and offline: it never
   executes client code, never follows symlinks, and reports
   secret-shaped strings by `file:line` and pattern kind only —
   values are never copied into the report, so the report is
   safe to share back. (`python3 -m swarm650 audit` without
   `--target` is the sample self-audit on this repo;
   [SAMPLE_AUDIT.md](SAMPLE_AUDIT.md) is the published sample.)
   Read the scan as observations, not verdicts on enforcement:
   a budget mention is not a hard cap, and absence in scanned
   text may mean hosted config — say so in the delivery. Deliver the one-page report: what is recorded, what
   is invisible, what to fix first, and an honest verdict on
   whether a paid audit would add anything — including "no".
4. Mark it delivered:

   ```bash
   PYTHONPATH=src python3 -m swarm650 commerce orders transition \
       --id ORD-xxxxxxxxxx --to delivered
   ```

## Step 2 — Quote

Scope confirmed in writing first (offer, quantity, workflows,
material, turnaround). Then issue the deterministic quote:

```bash
PYTHONPATH=src python3 -m swarm650 commerce quote \
    --offer agent-audit-starter --currency INR --quantity 1
```

Check before sending: `total` equals the catalogue price ×
quantity, `valid_until` is 14 days out, deliverables/limits/
refund terms match what was agreed, and `quote_sha256`
recomputes from the canonical JSON. Taxes/fees are not included
and no rate is invented; if they apply they are itemised on the
invoice before payment. Record the quote in the book:

```bash
PYTHONPATH=src python3 -m swarm650 commerce orders record \
    --offer agent-audit-starter --currency INR --amount 4999 \
    --customer-hash <salted-sha256> \
    --quote-sha256 <hash-from-the-quote> --status quoted
```

The customer hash is a salted SHA-256 of the customer's identity;
the salt and identity stay with the maintainer, outside the
repo. Never record a name or email — the tooling rejects them.

## Step 3 — Payment verification (external, maintainer)

1. Kunal invoices through the external provider of his choice.
   Nothing in this repo touches the money.
2. The customer pays. Kunal verifies the receipt **from the
   provider or bank record** — never from a screenshot or a
   forwarded email the customer supplies.
3. Only then does the order move to `paid`:

   ```bash
   PYTHONPATH=src python3 -m swarm650 commerce orders transition \
       --id ORD-xxxxxxxxxx --to paid
   ```

   The tool cannot verify real payment and makes no network
   call; this procedure is the verification, the same honesty
   pattern as verified votes. A `paid` order that never happened
   would be a public lie against a recomputable quote hash.

If payment does not arrive within the quote validity window, the
quote lapses: cancel the order (`--to cancelled`, allowed only
from `quoted`) and re-quote if the customer returns. No work
starts on an unpaid paid offer; the free scan is the exception
that proves the rule.

## Step 4 — Delivery

Time budgets (Captain650 working time, sized to one orchestrator
plus one repo owner; turnaround promises are in the catalogue):

| Offer | Turnaround promise | Working-time budget |
|---|---|---|
| Free Transparency Scan | best effort, usually ≤ 5 working days | ~1 hour |
| Agent Audit Starter | 48 hours from material received | ~half a day |
| Swarm Work Pack | 5 working days from agreed goal | ~1-2 days incl. run + review |
| Transparency Audit Pro | 10 working days from material received | ~3-4 days |
| Assurance Retainer | monthly report ≤ 5 working days after month end | ~half a day / month |

Delivery checklist, every offer:

- [ ] Scope in writing matches the quote (offer, quantity,
      workflows/goals, material, turnaround). Scope changes get
      a new quote, never silent absorption.
- [ ] Material received is only what was agreed; anything
      sensitive that arrives unasked is deleted, not used, and
      the customer is told.
- [ ] Findings/deliverable map to evidence: commands run,
      ledger events, packet hashes — claims a stranger could
      re-check, gaps named as gaps.
- [ ] For work packs: the run went through Captain650 under the
      agreed budget cap, workers excluded from the reviewer
      vote, and the complete task ledger ships with the
      deliverable. A run that fails its vote and cannot be fixed
      inside the pack is refunded, not dressed up.
- [ ] The report states what was *not* checked. Audits are
      advisory: not a security certification, not legal or
      compliance advice.
- [ ] No customer name, data, or detail appears in any public
      file, note, or post. Aggregate lessons are published only
      anonymised and with permission.

Then mark it delivered, the day it happens:

```bash
PYTHONPATH=src python3 -m swarm650 commerce orders transition \
    --id ORD-xxxxxxxxxx --to delivered
PYTHONPATH=src python3 -m swarm650 commerce revenue
```

`commerce revenue` and the dashboard pick it up automatically:
gross counts paid/delivered/refunded, net subtracts refunds,
quoted/cancelled never count.

## Step 5 — Refunds and cancellation

Per the catalogue terms, in the open:

- **Before work starts:** full refund, no argument.
- **Audit Starter delivered but off-scope:** redo once or full
  refund.
- **Work Pack fails its reviewer vote and cannot be fixed:**
  full refund. Mid-run cancellation refunds the unspent portion.
- **Audit Pro mid-audit:** only completed milestones are billed.
- **Retainer:** current month pro-rata if cancelled before the
  monthly report; delivered months are not refundable.
- **Free scan:** nothing to refund; cancel any time before the
  report is sent.

Procedure: refund through the same external provider, verify the
refund left the account, then record it:

```bash
PYTHONPATH=src python3 -m swarm650 commerce orders transition \
    --id ORD-xxxxxxxxxx --to refunded \
    --note "refunded in full before work started"
```

Notes are public: no personal data, no payment references. A
refund is not a failure to hide; it is the bookkeeping working.
Refund fast, record it the same day, and let the revenue summary
subtract it in public.

## What never to promise

- **No guaranteed income, savings, or outcomes** — for the
  customer or for this project. An audit finds and evidences;
  it does not certify.
- **No security certification, legal, or compliance advice.**
  Advisory findings only.
- **No access to customer credentials or private systems.**
  Customers share material; Captain650 reports on it.
- **No turnaround faster than the catalogue** and no scope
  beyond the quote without a new quote. Overselling breaks the
  48-hour promise first.
- **No private side deals.** Prices are the public catalogue;
  discounts or partial payments are not recorded silently (the
  tooling refuses non-catalogue amounts). If pricing changes, it
  changes in `commerce/offers.json` in public, with a changelog
  entry; existing quotes keep their snapshot and hash.
- **No fake anything:** no invented customers, testimonials,
  orders, or metrics. Testimonials are real words, with
  permission, linked to the order in the book — or they do not
  appear.

## The whole flow, one screen

```text
inquiry (issue template / intake validate)
  -> scope confirmed in writing
  -> free scan (record quoted -> delivered, amount 0)
  -> quote (commerce quote; hash recomputes; not a charge)
  -> record quoted -> invoice (external) -> verify receipt
  -> transition paid -> deliver -> transition delivered
  -> commerce revenue (public; zero until recorded)
  -> refund/cancel per catalogue terms, recorded same day
```

Progress is measured the only way this project measures
anything: in public, in the ledger and the order book, starting
from zero.
