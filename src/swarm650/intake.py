"""Client intake kit: non-sensitive scoping in, deterministic
suggestion out (v1.5).

The earning engine (v1.2) sells audits and work packs; this module
is the front door, and it is deliberately narrow:

- An intake is a small JSON document of *scoping* facts only:
  which offer is wanted (or "not-sure"), how many agent workflows,
  team-size band, stack, what material can be shared, what records
  and budget controls exist today, timeline, and a short goal
  summary. There is no field for a name, email, phone, address, or
  credential — and validation rejects secrets-shaped and
  PII-shaped fields and values (the same scans as the commerce
  files), plus phone/card-shaped digit sequences in free text.
- Validation is local and read-only: no network call, nothing is
  recorded, nothing leaves the machine. The GitHub issue template
  (``.github/ISSUE_TEMPLATE/audit_work_pack_request.md``) mirrors
  these fields for people who prefer to start in public, with the
  same warning: an issue is public, so share scoping facts only.
- The summary is deterministic: the same intake always produces
  the same scoping summary, the same suggested offer with stated
  reasons, and the same quote inputs (offer, currency, quantity)
  for ``commerce quote``. A suggestion is not a quote, not a
  charge, and not a promise of availability — the maintainer
  confirms scope in writing before any quote is accepted
  (docs/RUNBOOK.md).
"""
import hashlib
import re

from .commerce import (CURRENCIES, DEFAULT_OFFERS, assert_no_pii,
                       get_offer, load_offers)
from .registry import assert_no_secrets
from .release import canonical_bytes

INTAKE_FORMAT = "captain650-swarm-intake/1"
INTAKE_SUMMARY_FORMAT = "captain650-swarm-intake-summary/1"

# Offers an intake may request. Sponsorship is excluded on
# purpose: it buys no service, so there is nothing to scope.
REQUESTABLE_OFFERS = ("free-scan", "agent-audit-starter",
                      "swarm-work-pack", "transparency-audit-pro",
                      "assurance-retainer")
NOT_SURE = "not-sure"
INTENTS = ("assess-transparency", "produce-deliverable",
           "ongoing-assurance", NOT_SURE)
TEAM_SIZES = ("solo", "2-5", "6-20", "21+")
AGENT_STACKS = ("custom-python", "langchain", "crewai", "autogen",
                "openai-agents", "mcp", "local-models", "other",
                "none-yet")
MATERIAL_KINDS = ("public-repo", "private-repo-description",
                  "architecture-doc", "sample-logs-redacted",
                  "screenshots-redacted", "goal-statement",
                  "none-yet")
RECORDS_TODAY = ("none", "spreadsheets", "provider-dashboard",
                 "custom-logs", "hash-chained-ledger", NOT_SURE)
BUDGET_CONTROLS = ("none", "manual", "provider-limits",
                   "hard-caps-in-code", NOT_SURE)
TIMELINES = ("exploring", "this-month", "this-quarter", "urgent")

# Workflows one unit of each offer covers, from the catalogue
# limits in commerce/offers.json. Quantity is how many units the
# scope needs; the quote engine prices quantity from there.
_WORKFLOWS_PER_UNIT = {
    "free-scan": 1,
    "agent-audit-starter": 1,
    "swarm-work-pack": 1,       # one goal per pack
    "transparency-audit-pro": 3,
    "assurance-retainer": 1,    # one system; quantity = months
}

_FIELDS = {"format", "requested_offer", "intent", "currency",
           "workflows", "team_size", "agent_stack",
           "material_available", "records_today", "budget_controls",
           "timeline", "goal_summary", "constraints",
           "acknowledgements"}
_REQUIRED = _FIELDS - {"constraints"}
_ACK_FIELDS = {"nothing_sensitive_shared",
               "understand_issue_is_public"}
# Long digit runs in free text are how phone numbers, card numbers
# and account numbers sneak into a "scoping" document. Dates and
# prices are short; 9+ digits (allowing spaces/dashes) is not.
_DIGIT_RUN_RE = re.compile(r"\d[\d\s-]{7,}\d")


def intake_template() -> dict:
    """A blank intake with example-shaped values, ready to edit.

    The values are placeholders, not a real customer: edit every
    field before validating. The template itself validates, so a
    stranger can see the exact expected shape.
    """
    return {
        "format": INTAKE_FORMAT,
        "requested_offer": NOT_SURE,
        "intent": "assess-transparency",
        "currency": "INR",
        "workflows": 1,
        "team_size": "solo",
        "agent_stack": ["custom-python"],
        "material_available": ["goal-statement"],
        "records_today": "none",
        "budget_controls": "none",
        "timeline": "exploring",
        "goal_summary": "Replace this with one or two sentences: "
                        "what your agents do and what you cannot "
                        "currently prove about their decisions "
                        "or costs. No names, no customer data, "
                        "no credentials.",
        "constraints": [],
        "acknowledgements": {
            "nothing_sensitive_shared": True,
            "understand_issue_is_public": True,
        },
    }


def _check_enum(value, what, allowed):
    if value not in allowed:
        raise ValueError(f"{what} must be one of {list(allowed)}")


def _check_enum_list(value, what, allowed, max_items):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{what} must be a non-empty list")
    if len(value) > max_items:
        raise ValueError(f"{what} has more than {max_items} items")
    for item in value:
        _check_enum(item, f"{what} item", allowed)
    if len(set(value)) != len(value):
        raise ValueError(f"{what} contains duplicates")


def _check_text(value, what, max_len):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what} must be a non-empty string")
    if len(value) > max_len:
        raise ValueError(f"{what} is longer than {max_len} characters")
    if _DIGIT_RUN_RE.search(value):
        raise ValueError(
            f"{what} contains a long digit sequence (phone/card/"
            f"account-shaped); intake is scoping facts only — "
            f"never share contact details, payment data, or "
            f"customer data")


def validate_intake(intake) -> dict:
    """Validate an intake dict; return it or raise ValueError."""
    if not isinstance(intake, dict):
        raise ValueError("intake must be a JSON object")
    assert_no_secrets(intake)
    assert_no_pii(intake)
    unknown = set(intake) - _FIELDS
    if unknown:
        raise ValueError(
            f"unknown intake fields {sorted(unknown)}; allowed: "
            f"{sorted(_FIELDS)} (there is deliberately no field "
            f"for a name, email, or credential)")
    missing = _REQUIRED - set(intake)
    if missing:
        raise ValueError(f"intake missing fields {sorted(missing)}")
    if intake.get("format") != INTAKE_FORMAT:
        raise ValueError(f"intake format must be {INTAKE_FORMAT!r}")
    _check_enum(intake["requested_offer"], "requested_offer",
                REQUESTABLE_OFFERS + (NOT_SURE,))
    _check_enum(intake["intent"], "intent", INTENTS)
    _check_enum(intake["currency"], "currency", CURRENCIES)
    workflows = intake["workflows"]
    if not isinstance(workflows, int) \
            or isinstance(workflows, bool) \
            or workflows < 1 or workflows > 10:
        raise ValueError(
            "workflows must be an integer from 1 to 10 (scope "
            "larger systems in writing with the maintainer)")
    _check_enum(intake["team_size"], "team_size", TEAM_SIZES)
    _check_enum_list(intake["agent_stack"], "agent_stack",
                     AGENT_STACKS, len(AGENT_STACKS))
    if "none-yet" in intake["agent_stack"] \
            and len(intake["agent_stack"]) > 1:
        raise ValueError(
            "agent_stack: 'none-yet' cannot be combined with a stack")
    _check_enum_list(intake["material_available"],
                     "material_available", MATERIAL_KINDS,
                     len(MATERIAL_KINDS))
    if "none-yet" in intake["material_available"] \
            and len(intake["material_available"]) > 1:
        raise ValueError(
            "material_available: 'none-yet' cannot be combined "
            "with material")
    _check_enum(intake["records_today"], "records_today",
                RECORDS_TODAY)
    _check_enum(intake["budget_controls"], "budget_controls",
                BUDGET_CONTROLS)
    _check_enum(intake["timeline"], "timeline", TIMELINES)
    _check_text(intake["goal_summary"], "goal_summary", 500)
    constraints = intake.get("constraints", [])
    if not isinstance(constraints, list) or len(constraints) > 5:
        raise ValueError("constraints must be a list of at most 5")
    for item in constraints:
        _check_text(item, "constraint", 200)
    acks = intake["acknowledgements"]
    if not isinstance(acks, dict) or set(acks) != _ACK_FIELDS:
        raise ValueError(
            f"acknowledgements must have exactly {sorted(_ACK_FIELDS)}")
    for field in sorted(_ACK_FIELDS):
        if acks[field] is not True:
            raise ValueError(
                f"acknowledgements.{field} must be true: intake "
                f"is scoping facts only, and a GitHub issue is "
                f"public — never share secrets, credentials, or "
                f"customer data")
    return intake


def intake_hash(intake) -> str:
    """SHA-256 of the intake's canonical JSON."""
    return hashlib.sha256(canonical_bytes(intake)).hexdigest()


def _quantity_for(offer_id, workflows):
    per_unit = _WORKFLOWS_PER_UNIT[offer_id]
    return -(-workflows // per_unit)  # ceil, integer-only


def _suggest(intake):
    """(offer_id, quantity, reasons) — deterministic, stated."""
    workflows = intake["workflows"]
    requested = intake["requested_offer"]
    if requested != NOT_SURE:
        quantity = _quantity_for(requested, workflows)
        reasons = [f"you requested {requested!r}; the suggestion "
                   f"keeps your choice and only sizes it"]
        if quantity > 1:
            reasons.append(
                f"{workflows} workflows need quantity {quantity} "
                f"of {requested!r} "
                f"({_WORKFLOWS_PER_UNIT[requested]} per unit in "
                f"the catalogue limits)")
        return requested, quantity, reasons
    intent = intake["intent"]
    if intent == "produce-deliverable":
        return "swarm-work-pack", workflows, [
            "intent is produce-deliverable: one Swarm Work Pack "
            "per goal, each with its full ledger trail"]
    if intent == "ongoing-assurance":
        return "assurance-retainer", 1, [
            "intent is ongoing-assurance: the retainer covers one "
            "agent system, quantity is months (start with 1)"]
    if workflows >= 2:
        quantity = _quantity_for("transparency-audit-pro", workflows)
        return "transparency-audit-pro", quantity, [
            f"{workflows} workflows exceed the Audit Starter's "
            f"one-workflow scope; the Pro audit covers up to "
            f"three workflows per unit"]
    if intake["material_available"] == ["none-yet"] \
            or intake["records_today"] == "none":
        return "free-scan", 1, [
            "one workflow and little to audit yet (no material "
            "ready or no records today): start with the free "
            "scan, which honestly reports whether a paid audit "
            "would add anything"]
    return "agent-audit-starter", 1, [
        "one workflow with material to share: the 48-hour Audit "
        "Starter is the fixed-price fit"]


def summarize_intake(intake, offers_path=DEFAULT_OFFERS) -> dict:
    """Validate an intake and produce the scoping summary.

    Read-only and local: no network call, nothing recorded. The
    suggested offer is checked against the public catalogue, and
    ``quote_inputs`` is exactly what ``commerce quote`` needs —
    a suggestion is not a quote, a charge, or a promise of
    availability (docs/RUNBOOK.md).
    """
    validate_intake(intake)
    catalogue = load_offers(offers_path)
    offer_id, quantity, reasons = _suggest(intake)
    offer = get_offer(catalogue, offer_id)
    currency = intake["currency"]
    unit = offer["prices"][currency]
    material = intake["material_available"]
    material_ready = material != ["none-yet"]
    warnings = []
    if not material_ready:
        warnings.append(
            "no material ready to share yet: the first step is "
            "agreeing what can be shared safely (a description "
            "or redacted samples — never credentials or "
            "customer data)")
    if intake["timeline"] == "urgent" \
            and offer_id in ("free-scan", "transparency-audit-pro"):
        warnings.append(
            f"timeline is urgent but {offer_id!r} turnaround is "
            f"{offer['turnaround']!r}; paid work is scheduled "
            f"first and no faster turnaround is promised")
    if intake["records_today"] == "none" \
            and offer_id != "free-scan":
        warnings.append(
            "no decision/cost records exist today: an audit can "
            "map the gaps and the smallest fix, but cannot "
            "reconstruct history that was never recorded")
    if offer_id == "assurance-retainer" \
            and intake["workflows"] > 1:
        warnings.append(
            "the retainer covers one agent system; multiple "
            "workflows in one system are fine, separate systems "
            "need separate scope in writing")
    next_steps = [
        "Maintainer confirms scope in writing (offer, quantity, "
        "material to share, turnaround) — nothing is agreed "
        "until then.",
        "Issue the quote from quote_inputs and check its "
        "quote_sha256 recomputes; a quote is not a charge.",
    ]
    if offer_id == "free-scan":
        next_steps.append(
            "Share only the agreed material; the one-page scan "
            "report says honestly whether a paid audit would "
            "add anything.")
    else:
        next_steps.append(
            "Pay by invoice / external provider only after the "
            "quote is accepted; payment is verified by the "
            "maintainer outside this repo before any order is "
            "recorded as paid (docs/RUNBOOK.md).")
    return {
        "format": INTAKE_SUMMARY_FORMAT,
        "valid": True,
        "intake_sha256": intake_hash(intake),
        "requested_offer": intake["requested_offer"],
        "suggested_offer": offer_id,
        "suggested_offer_name": offer["name"],
        "suggestion_reasons": reasons,
        "quote_inputs": {
            "offer_id": offer_id,
            "currency": currency,
            "quantity": quantity,
            "unit_price": unit,
            "total": unit * quantity,
            "command": "PYTHONPATH=src python3 -m swarm650 "
                       f"commerce quote --offer {offer_id} "
                       f"--currency {currency} "
                       f"--quantity {quantity}",
        },
        "scoping": {
            "intent": intake["intent"],
            "workflows": intake["workflows"],
            "team_size": intake["team_size"],
            "agent_stack": list(intake["agent_stack"]),
            "material_available": list(material),
            "records_today": intake["records_today"],
            "budget_controls": intake["budget_controls"],
            "timeline": intake["timeline"],
            "goal_summary": intake["goal_summary"],
            "constraints": list(intake.get("constraints", [])),
        },
        "readiness": {
            "material_ready": material_ready,
            "warnings": warnings,
        },
        "next_steps": next_steps,
        "privacy": "Scoping facts only: this summary contains no "
                   "name, contact detail, credential, or customer "
                   "data, and validation rejects intake that "
                   "tries to add any. Nothing was recorded and "
                   "no network call was made.",
        "note": "A suggestion is not a quote, not a charge, and "
                "not a promise of availability or turnaround; "
                "the maintainer confirms scope in writing first "
                "(docs/RUNBOOK.md). Revenue stays whatever the "
                "public order book says — zero until recorded.",
    }
