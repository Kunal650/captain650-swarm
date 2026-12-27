import copy
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650.cli import main
from swarm650.commerce import (OrderBook, get_offer, list_offers,
                               load_offers, load_revenue, make_quote,
                               quote_hash, revenue_summary,
                               validate_offers, validate_revenue,
                               verify_quote)

ROOT = Path(__file__).resolve().parents[1]
CUSTOMER = hashlib.sha256(b"salt:example-customer").hexdigest()


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CommerceTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = load_offers(ROOT / "commerce" / "offers.json")

    def test_shipped_catalogue_pricing_is_the_decided_model(self):
        prices = {o["id"]: o["prices"]
                  for o in self.catalogue["offers"]}
        self.assertEqual(prices["free-scan"], {"INR": 0, "USD": 0})
        self.assertEqual(prices["agent-audit-starter"],
                         {"INR": 4999, "USD": 99})
        self.assertEqual(prices["swarm-work-pack"],
                         {"INR": 9999, "USD": 199})
        self.assertEqual(prices["transparency-audit-pro"],
                         {"INR": 49999, "USD": 999})
        self.assertEqual(prices["assurance-retainer"],
                         {"INR": 24999, "USD": 499})
        self.assertEqual(prices["github-sponsors"],
                         {"INR": None, "USD": None})
        for offer in self.catalogue["offers"]:
            self.assertTrue(offer["deliverables"])
            self.assertTrue(offer["refund_terms"])
            self.assertTrue(offer["cancellation_terms"])

    def test_shipped_revenue_starts_at_zero(self):
        ledger = load_revenue(ROOT / "commerce" / "revenue-ledger.json")
        self.assertEqual(ledger["orders"], [])
        summary = revenue_summary(ledger)
        self.assertEqual(summary["orders"], 0)
        self.assertEqual(summary["revenue"]["INR"],
                         {"gross": 0, "refunds": 0, "net": 0})
        self.assertEqual(summary["revenue"]["USD"],
                         {"gross": 0, "refunds": 0, "net": 0})

    def test_validation_rejects_secrets_pii_and_bad_prices(self):
        bad = copy.deepcopy(self.catalogue)
        bad["offers"][0]["api_key"] = "nope"
        with self.assertRaises(ValueError):
            validate_offers(bad)
        bad = copy.deepcopy(self.catalogue)
        bad["offers"][0]["description"] = "contact me at a@b.example"
        with self.assertRaises(ValueError):
            validate_offers(bad)
        bad = copy.deepcopy(self.catalogue)
        bad["offers"][1]["prices"]["INR"] = -1
        with self.assertRaises(ValueError):
            validate_offers(bad)
        bad = copy.deepcopy(self.catalogue)
        bad["offers"][1]["deliverables"] = []
        with self.assertRaises(ValueError):
            validate_offers(bad)
        bad = copy.deepcopy(self.catalogue)
        bad["offers"][1]["prices"]["USD"] = None
        with self.assertRaises(ValueError):
            validate_offers(bad)
        bad = copy.deepcopy(self.catalogue)
        bad["offers"].append(copy.deepcopy(bad["offers"][0]))
        with self.assertRaises(ValueError):
            validate_offers(bad)

    def test_quote_is_deterministic_and_hash_verifiable(self):
        a = make_quote(self.catalogue, "agent-audit-starter", "INR",
                       issued_on="2026-12-27")
        b = make_quote(self.catalogue, "agent-audit-starter", "INR",
                       issued_on="2026-12-27")
        self.assertEqual(a, b)
        self.assertEqual(a["total"], 4999)
        self.assertEqual(a["valid_until"], "2027-01-10")
        self.assertTrue(verify_quote(a))
        self.assertEqual(quote_hash(a), a["quote_sha256"])
        tampered = dict(a, total=1)
        self.assertFalse(verify_quote(tampered))
        self.assertIn("not included", a["taxes_and_fees"])
        self.assertIn("not a charge", a["payment"])

    def test_quote_quantity_and_sponsorship_rules(self):
        q = make_quote(self.catalogue, "swarm-work-pack", "USD",
                       quantity=2, issued_on="2026-12-27")
        self.assertEqual((q["unit_price"], q["total"]), (199, 398))
        with self.assertRaises(ValueError):
            make_quote(self.catalogue, "github-sponsors", "INR")
        with self.assertRaises(ValueError):
            make_quote(self.catalogue, "swarm-work-pack", "EUR")
        with self.assertRaises(ValueError):
            make_quote(self.catalogue, "swarm-work-pack", "USD",
                       quantity=0)
        with self.assertRaises(ValueError):
            get_offer(self.catalogue, "nope")

    def _book(self, tmp):
        revenue = Path(tmp) / "revenue-ledger.json"
        revenue.write_text(json.dumps(
            {"format": "captain650-swarm-revenue-ledger/1",
             "version": 1, "note": "test", "orders": []}))
        return OrderBook(revenue, ROOT / "commerce" / "offers.json")

    def test_order_lifecycle_and_revenue_math(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = self._book(tmp)
            quote = make_quote(self.catalogue, "agent-audit-starter",
                               "INR", issued_on="2026-12-27")
            order = book.record(
                "agent-audit-starter", "INR", 4999, CUSTOMER,
                quote["quote_sha256"], status="quoted",
                recorded_on="2026-12-27")
            self.assertTrue(order["order_id"].startswith("ORD-"))
            # Quoted is not revenue.
            self.assertEqual(book.summary()["revenue"]["INR"]["net"], 0)
            book.transition(order["order_id"], "paid",
                            recorded_on="2026-12-28")
            self.assertEqual(book.summary()["revenue"]["INR"],
                             {"gross": 4999, "refunds": 0, "net": 4999})
            book.transition(order["order_id"], "delivered",
                            recorded_on="2026-12-30")
            book.transition(order["order_id"], "refunded",
                            note="report did not cover agreed workflow",
                            recorded_on="2026-12-31")
            self.assertEqual(book.summary()["revenue"]["INR"],
                             {"gross": 4999, "refunds": 4999, "net": 0})
            with self.assertRaises(ValueError):
                book.transition(order["order_id"], "paid")
            # The file on disk validates and holds no identity.
            raw = Path(book.revenue_path).read_text()
            validate_revenue(json.loads(raw))
            self.assertNotIn("example-customer", raw)
            self.assertIn(CUSTOMER, raw)

    def test_record_enforces_amount_hash_and_no_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = self._book(tmp)
            quote = make_quote(self.catalogue, "swarm-work-pack",
                               "USD", issued_on="2026-12-27")
            with self.assertRaises(ValueError):  # wrong amount
                book.record("swarm-work-pack", "USD", 1, CUSTOMER,
                            quote["quote_sha256"], status="paid")
            with self.assertRaises(ValueError):  # name, not a hash
                book.record("swarm-work-pack", "USD", 199,
                            "Some Customer", quote["quote_sha256"],
                            status="paid")
            with self.assertRaises(ValueError):  # email, not a hash
                book.record("swarm-work-pack", "USD", 199,
                            "a@b.example", quote["quote_sha256"],
                            status="paid")
            with self.assertRaises(ValueError):  # bad starting status
                book.record("swarm-work-pack", "USD", 199, CUSTOMER,
                            quote["quote_sha256"], status="delivered")
            book.record("swarm-work-pack", "USD", 199, CUSTOMER,
                        quote["quote_sha256"], status="paid",
                        recorded_on="2026-12-27")
            with self.assertRaises(ValueError):  # duplicate
                book.record("swarm-work-pack", "USD", 199, CUSTOMER,
                            quote["quote_sha256"], status="paid")
            self.assertEqual(book.summary()["revenue"]["USD"]["net"],
                             199)

    def test_illegal_transitions_and_pii_notes_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = self._book(tmp)
            quote = make_quote(self.catalogue, "free-scan", "INR",
                               issued_on="2026-12-27")
            order = book.record("free-scan", "INR", 0, CUSTOMER,
                                quote["quote_sha256"],
                                recorded_on="2026-12-27")
            with self.assertRaises(ValueError):  # quoted -> delivered
                book.transition(order["order_id"], "delivered")
            with self.assertRaises(ValueError):  # PII in a public note
                book.transition(order["order_id"], "cancelled",
                                note="customer a@b.example cancelled")
            book.transition(order["order_id"], "cancelled",
                            recorded_on="2026-12-28")
            self.assertEqual(book.summary()["orders"], 1)
            self.assertEqual(book.summary()["revenue"]["INR"]["net"], 0)

    def test_revenue_validation_rejects_pii_fields(self):
        ledger = {"format": "captain650-swarm-revenue-ledger/1",
                  "version": 1, "orders": [{
                      "order_id": "ORD-0123456789",
                      "offer_id": "agent-audit-starter",
                      "currency": "INR", "amount": 4999, "quantity": 1,
                      "quote_sha256": "a" * 64,
                      "customer_hash": "b" * 64,
                      "customer_email": "a@b.example",
                      "status": "paid",
                      "history": [{"status": "paid",
                                   "on": "2026-12-27"}]}]}
        with self.assertRaises(ValueError):
            validate_revenue(ledger)

    def test_cli_offers_quote_revenue(self):
        code, out, _ = run_cli(
            ["commerce", "offers", "--validate",
             "--offers", str(ROOT / "commerce" / "offers.json")])
        self.assertEqual(code, 0)
        self.assertIn("agent-audit-starter", json.loads(out)["offers"])
        code, out, _ = run_cli(
            ["commerce", "quote", "--offer", "agent-audit-starter",
             "--currency", "INR", "--issued-on", "2026-12-27",
             "--offers", str(ROOT / "commerce" / "offers.json")])
        self.assertEqual(code, 0)
        quote = json.loads(out)
        self.assertEqual(quote["total"], 4999)
        self.assertTrue(verify_quote(quote))
        code, out, _ = run_cli(
            ["commerce", "revenue",
             "--offers", str(ROOT / "commerce" / "offers.json"),
             "--revenue",
             str(ROOT / "commerce" / "revenue-ledger.json")])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["orders"], 0)
        code, _, err = run_cli(
            ["commerce", "quote", "--offer", "github-sponsors",
             "--offers", str(ROOT / "commerce" / "offers.json")])
        self.assertEqual(code, 2)
        self.assertIn("error", json.loads(err))

    def test_cli_orders_record_and_transition(self):
        with tempfile.TemporaryDirectory() as tmp:
            revenue = Path(tmp) / "revenue-ledger.json"
            revenue.write_text(json.dumps(
                {"format": "captain650-swarm-revenue-ledger/1",
                 "version": 1, "note": "test", "orders": []}))
            offers = str(ROOT / "commerce" / "offers.json")
            quote = make_quote(self.catalogue, "agent-audit-starter",
                               "USD", issued_on="2026-12-27")
            code, out, _ = run_cli(
                ["commerce", "orders", "record",
                 "--offer", "agent-audit-starter", "--currency", "USD",
                 "--amount", "99", "--customer-hash", CUSTOMER,
                 "--quote-sha256", quote["quote_sha256"],
                 "--status", "paid", "--recorded-on", "2026-12-27",
                 "--offers", offers, "--revenue", str(revenue)])
            self.assertEqual(code, 0)
            order_id = json.loads(out)["order_id"]
            code, out, _ = run_cli(
                ["commerce", "orders", "transition", "--id", order_id,
                 "--to", "delivered", "--recorded-on", "2026-12-29",
                 "--offers", offers, "--revenue", str(revenue)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["status"], "delivered")
            code, out, _ = run_cli(
                ["commerce", "revenue", "--offers", offers,
                 "--revenue", str(revenue)])
            self.assertEqual(
                json.loads(out)["revenue"]["USD"]["net"], 99)

    def test_list_offers_sorted(self):
        ids = [o["id"] for o in list_offers(self.catalogue)]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), 6)


if __name__ == "__main__":
    unittest.main()
