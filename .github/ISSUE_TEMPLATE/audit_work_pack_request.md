---
name: Audit / work-pack request
about: Scope a Free Transparency Scan, audit, or Swarm Work Pack (scoping facts only — this issue is public)
title: "[intake] "
labels: intake
---

<!--
STOP — READ THIS FIRST. This issue is PUBLIC.

Share scoping facts only. NEVER post:
- secrets, API keys, passwords, tokens, or credentials of any kind
- customer data, user data, or private logs
- your email, phone number, address, or payment details
- private repo contents or anything you would not publish

Captain650 never needs your credentials or access to your private
systems. Material for an audit is agreed in writing first and shared
only through a channel the maintainer confirms — never in this issue.
If you already posted something sensitive, delete it and rotate the
credential; editing is not enough.

How this works: fill in the scoping fields below (they mirror
`python3 -m swarm650 intake template`), Captain650 replies with a
suggested offer and scope, and nothing is agreed — and no quote is
accepted — until scope is confirmed in writing. A quote is not a
charge; no payment is processed in this repo. Prices, deliverables
and refund terms: commerce/offers.json and docs/EARNING.md.
Delivery steps: docs/RUNBOOK.md. Revenue so far is public and
starts at zero: commerce/revenue-ledger.json.
-->

## Scoping (non-sensitive facts only)

- **Requested offer:** free-scan / agent-audit-starter /
  swarm-work-pack / transparency-audit-pro / assurance-retainer /
  not-sure
- **Intent:** assess-transparency / produce-deliverable /
  ongoing-assurance / not-sure
- **Currency:** INR / USD
- **Agent workflows in scope (1-10):**
- **Team size:** solo / 2-5 / 6-20 / 21+
- **Agent stack:** custom-python / langchain / crewai / autogen /
  openai-agents / mcp / local-models / other / none-yet
- **Material you could share (agreed in writing first):**
  public-repo / private-repo-description / architecture-doc /
  sample-logs-redacted / screenshots-redacted / goal-statement /
  none-yet
- **Decision/cost records today:** none / spreadsheets /
  provider-dashboard / custom-logs / hash-chained-ledger / not-sure
- **Budget controls today:** none / manual / provider-limits /
  hard-caps-in-code / not-sure
- **Timeline:** exploring / this-month / this-quarter / urgent

## Goal summary

<!-- One or two sentences: what your agents do and what you cannot
     currently prove about their decisions or costs. No names, no
     customer data, no credentials, no contact details. -->

## Constraints (optional, max 5, non-sensitive)

<!-- e.g. "report must be in Markdown", "no code changes, advice
     only". Nothing secret or personal. -->

## Acknowledgements (both required)

- [ ] This issue contains no secrets, credentials, customer data,
      or contact/payment details.
- [ ] I understand this issue is public, that a suggestion is not
      a quote or a promise of availability, and that scope is
      confirmed in writing before any quote is accepted.

## Optional: the same intake as JSON

<!-- You can validate locally first — nothing leaves your machine:
     PYTHONPATH=src python3 -m swarm650 intake template > intake.json
     # edit intake.json, then:
     PYTHONPATH=src python3 -m swarm650 intake validate --record intake.json
     Pasting the JSON here is optional; the fields above are enough. -->

```json
{
  "format": "captain650-swarm-intake/1",
  "requested_offer": "not-sure",
  "intent": "assess-transparency",
  "currency": "INR",
  "workflows": 1,
  "team_size": "solo",
  "agent_stack": ["custom-python"],
  "material_available": ["goal-statement"],
  "records_today": "none",
  "budget_controls": "none",
  "timeline": "exploring",
  "goal_summary": "What your agents do and what you cannot prove.",
  "constraints": [],
  "acknowledgements": {
    "nothing_sensitive_shared": true,
    "understand_issue_is_public": true
  }
}
```
