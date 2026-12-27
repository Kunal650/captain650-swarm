"""Earning engine: public offers, deterministic quotes, a
privacy-safe order book, and a public revenue ledger (v1.2).

The model (docs/EARNING.md): the open-source core is free; what is
sold is Captain650's *service* — transparent AI-agent audits and
fixed-price swarm work packs for indie hackers and small teams,
priced India-first in INR with a global USD price. This module is
the bookkeeping, and it is deliberately boring:

- ``commerce/offers.json`` is a validated public catalogue. It can
  never carry a credential (the same secrets scan as the worker
  registry) and prices are plain non-negative integers.
- A quote is a deterministic document: canonical JSON plus its
  SHA-256, so anyone can recompute the hash and check a quote was
  not altered. A quote is **not a charge**: this code processes no
  payments and collects no card data, ever. Payment happens
  outside this repo (invoice / payment provider), and taxes/fees
  are explicitly not included in the quoted total.
- ``commerce/revenue-ledger.json`` is the public order book and
  revenue ledger. It ships at **zero**: zero orders, zero revenue,
  clearly labelled — no fake sales, customers, or testimonials.
  An order records the customer only as a salted SHA-256 hash
  (``customer_hash``); the salt and the identity behind it stay
  with the maintainer, outside the repo. Names, emails, phone
  numbers, addresses and other PII-shaped fields or values are
  rejected in code, as are secrets.
- Recording a ``paid`` order requires explicit offer, currency,
  amount, quantity, quote hash and customer hash, and the amount
  must equal the catalogue price for that quantity. Honest scope,
  same pattern as verified votes (v0.7): the tool cannot verify
  real payment and makes no network call — the maintainer must
  verify the receipt first (docs/EARNING.md), and the stored quote
  hash + amount make a fabricated order checkable against the
  public catalogue.
"""
import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path

from .registry import assert_no_secrets
from .release import canonical_bytes

OFFERS_FORMAT = "captain650-swarm-offers/1"
QUOTE_FORMAT = "captain650-swarm-quote/1"
REVENUE_FORMAT = "captain650-swarm-revenue-ledger/1"
DEFAULT_OFFERS = "commerce/offers.json"
DEFAULT_REVENUE = "commerce/revenue-ledger.json"

CURRENCIES = ("INR", "USD")
OFFER_KINDS = ("scan", "audit", "work-pack", "retainer", "sponsorship")
BILLING = ("free", "one-time", "monthly", "sponsor-chosen")
ORDER_STATUSES = ("quoted", "paid", "delivered", "refunded",
                  "cancelled")
# Lifecycle: quoted -> paid -> delivered; a refund can follow a
# payment or a delivery; only an unpaid quote can be cancelled.
TRANSITIONS = {
    "quoted": ("paid", "cancelled"),
    "paid": ("delivered", "refunded"),
    "delivered": ("refunded",),
    "refunded": (),
    "cancelled": (),
}
QUOTE_VALID_DAYS = 14

_OFFER_FIELDS = {"id", "name", "kind", "description", "prices",
                 "billing", "turnaround", "deliverables", "limits",
                 "refund_terms", "cancellation_terms"}
_ORDER_FIELDS = {"order_id", "offer_id", "currency", "amount",
                 "quantity", "quote_sha256", "customer_hash",
                 "status", "history"}
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Field names that must never appear in the public commerce files:
# they would identify a customer. The only customer reference
# allowed is customer_hash.
_PII_FIELD_MARKERS = ("email", "phone", "address", "customer_name",
                      "full_name", "contact", "gstin", "pan_number",
                      "card", "bank", "upi")


def assert_no_pii(obj, path="$"):
    """Raise ValueError on PII-shaped field names or email values.

    The public order book identifies a customer only by salted
    hash; anything that could name or contact a person is refused
    before it can be written.
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            lowered = str(key).lower()
            for marker in _PII_FIELD_MARKERS:
                if marker in lowered:
                    raise ValueError(
                        f"PII-shaped field {path}.{key} is not allowed "
                        f"in public commerce data; customers are "
                        f"recorded only as customer_hash")
            assert_no_pii(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for i, value in enumerate(obj):
            assert_no_pii(value, f"{path}[{i}]")
    elif isinstance(obj, str) and _EMAIL_RE.search(obj):
        raise ValueError(
            f"email-shaped value at {path} is not allowed in "
            f"public commerce data")


def _check_string(value, what, max_len):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what} must be a non-empty string")
    if len(value) > max_len:
        raise ValueError(f"{what} is longer than {max_len} characters")


def _check_string_list(value, what, max_items, max_len):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{what} must be a non-empty list")
    if len(value) > max_items:
        raise ValueError(f"{what} has more than {max_items} items")
    for item in value:
        _check_string(item, f"{what} item", max_len)
    if len(set(value)) != len(value):
        raise ValueError(f"{what} contains duplicates")


def _check_date(value, what):
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ValueError(f"{what} must be a YYYY-MM-DD date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{what} is not a real calendar date: {value!r}")


def validate_offers(catalogue) -> dict:
    """Validate an offer catalogue dict; return it or raise ValueError."""
    if not isinstance(catalogue, dict):
        raise ValueError("offer catalogue must be a JSON object")
    assert_no_secrets(catalogue)
    assert_no_pii(catalogue)
    if catalogue.get("format") != OFFERS_FORMAT:
        raise ValueError(f"offers format must be {OFFERS_FORMAT!r}")
    version = catalogue.get("version")
    if not isinstance(version, int) or isinstance(version, bool) \
            or version < 1:
        raise ValueError("offers version must be a positive integer")
    offers = catalogue.get("offers")
    if not isinstance(offers, list) or not offers:
        raise ValueError("offers must be a non-empty list")
    seen = set()
    for offer in offers:
        if not isinstance(offer, dict):
            raise ValueError("each offer must be an object")
        unknown = set(offer) - _OFFER_FIELDS
        if unknown:
            raise ValueError(
                f"unknown offer fields {sorted(unknown)}; allowed: "
                f"{sorted(_OFFER_FIELDS)}")
        missing = _OFFER_FIELDS - set(offer)
        if missing:
            raise ValueError(f"offer missing fields {sorted(missing)}")
        oid = offer["id"]
        if not isinstance(oid, str) or not _ID_RE.match(oid):
            raise ValueError(f"offer id {oid!r} must be a lowercase slug")
        if oid in seen:
            raise ValueError(f"duplicate offer id {oid!r}")
        seen.add(oid)
        _check_string(offer["name"], f"offer {oid!r} name", 128)
        if offer["kind"] not in OFFER_KINDS:
            raise ValueError(
                f"offer {oid!r}: kind must be one of {OFFER_KINDS}")
        _check_string(offer["description"],
                      f"offer {oid!r} description", 1000)
        if offer["billing"] not in BILLING:
            raise ValueError(
                f"offer {oid!r}: billing must be one of {BILLING}")
        prices = offer["prices"]
        if not isinstance(prices, dict) \
                or set(prices) != set(CURRENCIES):
            raise ValueError(
                f"offer {oid!r}: prices must have exactly "
                f"{list(CURRENCIES)}")
        for currency in CURRENCIES:
            price = prices[currency]
            if price is None:
                if offer["kind"] != "sponsorship":
                    raise ValueError(
                        f"offer {oid!r}: only a sponsorship offer "
                        f"may have a null {currency} price")
                continue
            if not isinstance(price, int) or isinstance(price, bool) \
                    or price < 0:
                raise ValueError(
                    f"offer {oid!r}: {currency} price must be a "
                    f"non-negative integer (whole rupees/dollars)")
        if offer["billing"] == "free" and any(
                prices[c] != 0 for c in CURRENCIES):
            raise ValueError(
                f"offer {oid!r}: free billing requires zero prices")
        _check_string(offer["turnaround"],
                      f"offer {oid!r} turnaround", 128)
        _check_string_list(offer["deliverables"],
                           f"offer {oid!r} deliverables", 16, 300)
        _check_string_list(offer["limits"],
                           f"offer {oid!r} limits", 16, 300)
        _check_string(offer["refund_terms"],
                      f"offer {oid!r} refund_terms", 1000)
        _check_string(offer["cancellation_terms"],
                      f"offer {oid!r} cancellation_terms", 1000)
    return catalogue


def load_offers(path=DEFAULT_OFFERS) -> dict:
    """Load and validate the offer catalogue JSON file at ``path``."""
    p = Path(path)
    if not p.exists():
        raise ValueError(f"offer catalogue not found: {path}")
    try:
        catalogue = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"offer catalogue is not valid JSON: {exc}")
    return validate_offers(catalogue)


def get_offer(catalogue, offer_id) -> dict:
    validate_offers(catalogue)
    for offer in catalogue["offers"]:
        if offer["id"] == offer_id:
            return offer
    raise ValueError(
        f"unknown offer {offer_id!r}; offers are "
        f"{sorted(o['id'] for o in catalogue['offers'])}")


def list_offers(catalogue) -> list:
    """Offer summaries sorted by id (full entries via get_offer)."""
    validate_offers(catalogue)
    return [{
        "id": o["id"], "name": o["name"], "kind": o["kind"],
        "billing": o["billing"], "prices": o["prices"],
        "turnaround": o["turnaround"],
        "deliverables": len(o["deliverables"]),
    } for o in sorted(catalogue["offers"], key=lambda o: o["id"])]


def quote_hash(quote) -> str:
    """SHA-256 of the quote's canonical JSON, hash field excluded."""
    body = {k: v for k, v in quote.items() if k != "quote_sha256"}
    return hashlib.sha256(canonical_bytes(body)).hexdigest()


def make_quote(catalogue, offer_id, currency="INR", quantity=1,
               issued_on=None) -> dict:
    """Build a deterministic, hash-verifiable quote. Not a charge.

    The quote snapshots the offer's price, deliverables and terms
    at issue time; ``quote_sha256`` covers the whole document, so
    any later edit is detectable by recomputing it. Taxes and
    payment-provider fees are not included and no rate is invented
    here — if they apply, they are itemised on the actual invoice.
    """
    offer = get_offer(catalogue, offer_id)
    if currency not in CURRENCIES:
        raise ValueError(f"currency must be one of {CURRENCIES}")
    if not isinstance(quantity, int) or isinstance(quantity, bool) \
            or quantity < 1 or quantity > 100:
        raise ValueError("quantity must be an integer from 1 to 100")
    unit = offer["prices"][currency]
    if unit is None:
        raise ValueError(
            f"offer {offer_id!r} has no fixed {currency} price "
            f"(sponsor-chosen amount); it cannot be quoted")
    issued = _check_date(issued_on, "issued_on") if issued_on \
        else date.today()
    total = unit * quantity
    quote = {
        "format": QUOTE_FORMAT,
        "offer_id": offer["id"],
        "offer_name": offer["name"],
        "kind": offer["kind"],
        "billing": offer["billing"],
        "currency": currency,
        "unit_price": unit,
        "quantity": quantity,
        "total": total,
        "issued_on": issued.isoformat(),
        "valid_until": (issued + timedelta(
            days=QUOTE_VALID_DAYS)).isoformat(),
        "turnaround": offer["turnaround"],
        "deliverables": list(offer["deliverables"]),
        "limits": list(offer["limits"]),
        "refund_terms": offer["refund_terms"],
        "cancellation_terms": offer["cancellation_terms"],
        "taxes_and_fees": "not included in this total; if taxes or "
                          "payment-provider fees apply they are "
                          "itemised on the invoice before payment",
        "payment": "This quote is not a charge. No payment is "
                   "processed by this project and no card data is "
                   "collected; payment happens by invoice / "
                   "external payment provider after the quote is "
                   "accepted.",
        "note": "Deterministic quote: quote_sha256 is the SHA-256 "
                "of this document's canonical JSON (hash field "
                "excluded); anyone can recompute it.",
    }
    quote["quote_sha256"] = quote_hash(quote)
    return quote


def verify_quote(quote) -> bool:
    """True iff the quote's hash recomputes and fields are sane."""
    if not isinstance(quote, dict) \
            or quote.get("format") != QUOTE_FORMAT:
        return False
    digest = quote.get("quote_sha256")
    return isinstance(digest, str) and _HASH_RE.match(digest) \
        and quote_hash(quote) == digest


def validate_revenue(ledger) -> dict:
    """Validate a revenue-ledger dict; return it or raise ValueError."""
    if not isinstance(ledger, dict):
        raise ValueError("revenue ledger must be a JSON object")
    assert_no_secrets(ledger)
    assert_no_pii(ledger)
    if ledger.get("format") != REVENUE_FORMAT:
        raise ValueError(f"revenue format must be {REVENUE_FORMAT!r}")
    version = ledger.get("version")
    if not isinstance(version, int) or isinstance(version, bool) \
            or version < 1:
        raise ValueError("revenue version must be a positive integer")
    orders = ledger.get("orders")
    if not isinstance(orders, list):
        raise ValueError("revenue orders must be a list")
    seen = set()
    for order in orders:
        if not isinstance(order, dict):
            raise ValueError("each order must be an object")
        unknown = set(order) - _ORDER_FIELDS
        if unknown:
            raise ValueError(
                f"unknown order fields {sorted(unknown)}; allowed: "
                f"{sorted(_ORDER_FIELDS)}")
        missing = _ORDER_FIELDS - set(order)
        if missing:
            raise ValueError(f"order missing fields {sorted(missing)}")
        oid = order["order_id"]
        if not isinstance(oid, str) or not oid.startswith("ORD-") \
                or len(oid) != 14:
            raise ValueError(f"order_id {oid!r} is malformed")
        if oid in seen:
            raise ValueError(f"duplicate order_id {oid!r}")
        seen.add(oid)
        if not isinstance(order["offer_id"], str) \
                or not _ID_RE.match(order["offer_id"]):
            raise ValueError(f"order {oid}: offer_id is malformed")
        if order["currency"] not in CURRENCIES:
            raise ValueError(
                f"order {oid}: currency must be one of {CURRENCIES}")
        amount = order["amount"]
        if not isinstance(amount, int) or isinstance(amount, bool) \
                or amount < 0:
            raise ValueError(
                f"order {oid}: amount must be a non-negative integer")
        quantity = order["quantity"]
        if not isinstance(quantity, int) \
                or isinstance(quantity, bool) or quantity < 1:
            raise ValueError(
                f"order {oid}: quantity must be a positive integer")
        for field in ("quote_sha256", "customer_hash"):
            if not isinstance(order[field], str) \
                    or not _HASH_RE.match(order[field]):
                raise ValueError(
                    f"order {oid}: {field} must be a SHA-256 hex "
                    f"digest (customers are recorded only as a "
                    f"salted hash)")
        if order["status"] not in ORDER_STATUSES:
            raise ValueError(
                f"order {oid}: status must be one of {ORDER_STATUSES}")
        history = order["history"]
        if not isinstance(history, list) or not history:
            raise ValueError(f"order {oid}: history must be non-empty")
        previous = None
        for step in history:
            if not isinstance(step, dict) \
                    or set(step) - {"status", "on", "note"} \
                    or "status" not in step or "on" not in step:
                raise ValueError(
                    f"order {oid}: history steps carry status, on, "
                    f"and optionally note")
            if step["status"] not in ORDER_STATUSES:
                raise ValueError(
                    f"order {oid}: bad history status "
                    f"{step['status']!r}")
            _check_date(step["on"], f"order {oid} history date")
            if "note" in step:
                _check_string(step["note"], f"order {oid} note", 500)
            if previous is not None \
                    and step["status"] not in TRANSITIONS[previous]:
                raise ValueError(
                    f"order {oid}: illegal transition "
                    f"{previous} -> {step['status']}")
            previous = step["status"]
        if history[0]["status"] not in ("quoted", "paid"):
            raise ValueError(
                f"order {oid}: history must start quoted or paid")
        if previous != order["status"]:
            raise ValueError(
                f"order {oid}: status does not match its history")
    return ledger


def load_revenue(path=DEFAULT_REVENUE) -> dict:
    """Load and validate the revenue ledger JSON file at ``path``."""
    p = Path(path)
    if not p.exists():
        raise ValueError(f"revenue ledger not found: {path}")
    try:
        ledger = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"revenue ledger is not valid JSON: {exc}")
    return validate_revenue(ledger)


def revenue_summary(ledger) -> dict:
    """Revenue computed from the order book; zero when it is empty.

    Gross counts money recorded as received (paid, delivered and
    since-refunded orders); net subtracts refunds. Quoted and
    cancelled orders never count as revenue.
    """
    validate_revenue(ledger)
    by_status = {s: 0 for s in ORDER_STATUSES}
    per_currency = {c: {"gross": 0, "refunds": 0, "net": 0}
                    for c in CURRENCIES}
    per_offer = {}
    for order in ledger["orders"]:
        by_status[order["status"]] += 1
        bucket = per_currency[order["currency"]]
        offer_bucket = per_offer.setdefault(
            order["offer_id"],
            {c: {"gross": 0, "refunds": 0, "net": 0}
             for c in CURRENCIES})
        if order["status"] in ("paid", "delivered", "refunded"):
            bucket["gross"] += order["amount"]
            offer_bucket[order["currency"]]["gross"] += order["amount"]
        if order["status"] == "refunded":
            bucket["refunds"] += order["amount"]
            offer_bucket[order["currency"]]["refunds"] += \
                order["amount"]
    for bucket in list(per_currency.values()) + [
            b for offers in per_offer.values() for b in offers.values()]:
        bucket["net"] = bucket["gross"] - bucket["refunds"]
    return {
        "format": REVENUE_FORMAT,
        "orders": len(ledger["orders"]),
        "by_status": by_status,
        "revenue": per_currency,
        "by_offer": per_offer,
        "note": "Computed from the public order book. Quoted and "
                "cancelled orders are not revenue; refunds subtract "
                "from gross. Zero means zero: no sales are claimed "
                "that are not recorded here.",
    }


class OrderBook:
    """The public order book file, mutated only through validation."""

    def __init__(self, revenue_path=DEFAULT_REVENUE,
                 offers_path=DEFAULT_OFFERS):
        self.revenue_path = Path(revenue_path)
        self.offers_path = offers_path
        self.ledger = load_revenue(revenue_path)

    def save(self):
        validate_revenue(self.ledger)
        self.revenue_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.ledger, indent=2, sort_keys=True,
                          ensure_ascii=True) + "\n"
        self.revenue_path.write_text(text, encoding="utf-8")

    def list(self, status=None) -> list:
        if status is not None and status not in ORDER_STATUSES:
            raise ValueError(
                f"status must be one of {ORDER_STATUSES}")
        orders = sorted(self.ledger["orders"],
                        key=lambda o: o["order_id"])
        if status is not None:
            orders = [o for o in orders if o["status"] == status]
        return orders

    def summary(self) -> dict:
        return revenue_summary(self.ledger)

    def record(self, offer_id, currency, amount, customer_hash,
               quote_sha256, quantity=1, status="quoted",
               recorded_on=None) -> dict:
        """Record an order. Paid requires the catalogue amount.

        The tool cannot verify real payment: a maintainer records
        ``paid`` only after verifying the receipt outside this repo
        (docs/EARNING.md). What the tool does enforce: the offer
        exists, the amount equals the public catalogue price for
        the quantity, the customer is a salted hash and nothing
        else, and no PII or secret can enter the file.
        """
        catalogue = load_offers(self.offers_path)
        offer = get_offer(catalogue, offer_id)
        if currency not in CURRENCIES:
            raise ValueError(f"currency must be one of {CURRENCIES}")
        if status not in ("quoted", "paid"):
            raise ValueError(
                "a new order starts as quoted or paid; use a "
                "transition for delivered/refunded/cancelled")
        if not isinstance(quantity, int) \
                or isinstance(quantity, bool) \
                or quantity < 1 or quantity > 100:
            raise ValueError("quantity must be an integer from 1 to 100")
        unit = offer["prices"][currency]
        if unit is None:
            raise ValueError(
                f"offer {offer_id!r} has no fixed {currency} price; "
                f"sponsorships are not recorded as orders")
        if not isinstance(amount, int) or isinstance(amount, bool) \
                or amount != unit * quantity:
            raise ValueError(
                f"amount must equal the catalogue total "
                f"{unit * quantity} {currency} for {quantity} x "
                f"{offer_id!r}; discounts or partial payments are "
                f"not recorded silently")
        for field, value in (("customer_hash", customer_hash),
                             ("quote_sha256", quote_sha256)):
            if not isinstance(value, str) or not _HASH_RE.match(value):
                raise ValueError(
                    f"{field} must be a SHA-256 hex digest; "
                    f"customers are recorded only as a salted hash, "
                    f"never by name or contact detail")
        on = _check_date(recorded_on, "recorded_on") \
            if recorded_on else date.today()
        order_id = "ORD-" + hashlib.sha256(
            f"{customer_hash}\n{offer_id}\n{quote_sha256}".encode()
        ).hexdigest()[:10]
        if any(o["order_id"] == order_id
               for o in self.ledger["orders"]):
            raise ValueError(
                f"order {order_id} already recorded (same customer "
                f"hash, offer and quote); refusing a duplicate")
        order = {
            "order_id": order_id,
            "offer_id": offer_id,
            "currency": currency,
            "amount": amount,
            "quantity": quantity,
            "quote_sha256": quote_sha256,
            "customer_hash": customer_hash,
            "status": status,
            "history": [{"status": status, "on": on.isoformat()}],
        }
        assert_no_secrets(order)
        assert_no_pii(order)
        self.ledger["orders"].append(order)
        self.save()
        return order

    def transition(self, order_id, to_status, note=None,
                   recorded_on=None) -> dict:
        """Move an order along the lifecycle; illegal moves refuse."""
        if to_status not in ORDER_STATUSES:
            raise ValueError(
                f"status must be one of {ORDER_STATUSES}")
        for order in self.ledger["orders"]:
            if order["order_id"] == order_id:
                break
        else:
            raise ValueError(f"unknown order {order_id!r}")
        allowed = TRANSITIONS[order["status"]]
        if to_status not in allowed:
            raise ValueError(
                f"order {order_id}: {order['status']} -> "
                f"{to_status} is not allowed; allowed: "
                f"{list(allowed) or 'none (terminal)'}")
        on = _check_date(recorded_on, "recorded_on") \
            if recorded_on else date.today()
        step = {"status": to_status, "on": on.isoformat()}
        if note is not None:
            _check_string(note, "transition note", 500)
            step["note"] = note
        assert_no_secrets(step)
        assert_no_pii(step)
        order["history"].append(step)
        order["status"] = to_status
        self.save()
        return order
