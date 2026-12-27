"""v1.4 landing page + dashboard tests.

The page is a public claim surface, so the tests pin the honest
scope: the hero says deterministic agents (not LLMs), pricing and
revenue come from the public commerce files (zero rendered as
zero), the sample-audit verdict and its known gaps are shown, the
board goals and ledger status are rendered from repo state, and
the only absolute URLs are github.com/Kunal650 links plus this
page's own kunal650.github.io/captain650-swarm address — no external
assets, fonts, trackers, or JavaScript.
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from swarm650.dashboard import render_dashboard, write_dashboard

ROOT = Path(__file__).resolve().parents[1]


def render_root():
    return render_dashboard(
        ledger=str(ROOT / "transparency/ledger.jsonl"),
        board=str(ROOT / "board/tasks.json"),
        registry=str(ROOT / "registry/workers.json"),
        templates=str(ROOT / "templates/tasks.json"),
        offers=str(ROOT / "commerce/offers.json"),
        revenue=str(ROOT / "commerce/revenue-ledger.json"),
        sample_audit=str(ROOT / "docs/sample-audit.json"))


class TestLandingDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_root()

    def test_hero_is_honest_about_agents(self):
        self.assertIn("10,000 deterministic lightweight agents", self.page)
        self.assertIn("not\n10,000 LLMs", self.page)
        self.assertIn("Captain650, the boss", self.page)
        self.assertIn("10,000", self.page)
        self.assertIn("chain valid", self.page)

    def test_offers_pricing_and_revenue_at_zero(self):
        for text in ("Free Transparency Scan", "Agent Audit Starter",
                     "₹4,999", "$99", "Swarm Work Pack", "₹9,999",
                     "$199", "Transparency Audit Pro", "₹49,999",
                     "$999", "Assurance Retainer", "₹24,999/mo",
                     "$499/mo", "GitHub Sponsors", "sponsor-chosen"):
            self.assertIn(text, self.page)
        # Revenue is rendered from the order book: zero means zero.
        self.assertIn("0 orders", self.page)
        self.assertIn("net ₹0", self.page)
        self.assertIn("net $0", self.page)
        self.assertIn("Zero means zero", self.page)

    def test_sample_audit_verdict_and_known_gaps(self):
        sample = json.loads(
            (ROOT / "docs/sample-audit.json").read_text(encoding="utf-8"))
        self.assertIn(sample["verdict"], self.page)
        self.assertIn(
            f'{sample["summary"]["total"]} findings', self.page)
        self.assertIn(sample["report_sha256"][:16], self.page)
        for finding in sample["findings"]:
            if finding["status"] == "known-gap":
                self.assertIn(finding["title"], self.page)

    def test_board_goals_and_ledger_status(self):
        board = json.loads(
            (ROOT / "board/tasks.json").read_text(encoding="utf-8"))
        for goal in board["goals"]:
            self.assertIn(goal["id"], self.page)
            self.assertIn(goal["title"], self.page)
        entries = [json.loads(line) for line in
                   (ROOT / "transparency/ledger.jsonl")
                   .read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertIn(f"{len(entries)} entries", self.page)
        self.assertIn(entries[-1]["hash"][:16], self.page)

    def test_no_external_urls_except_kunal650_github(self):
        urls = re.findall(r"https?://[^\s\"'<>]+", self.page)
        self.assertTrue(urls)  # repo + sister-project links exist
        for url in urls:
            self.assertTrue(
                url.startswith("https://github.com/Kunal650/")
                or url.startswith(
                    "https://kunal650.github.io/captain650-swarm"),
                f"unexpected external URL: {url}")
        self.assertIn(
            "https://github.com/Kunal650/captain650-swarm", urls)
        self.assertIn(
            "https://github.com/Kunal650/captain650-janata", urls)
        self.assertIn(
            "https://kunal650.github.io/captain650-swarm/", urls)
        self.assertIn(
            "https://github.com/Kunal650/captain650-swarm/actions",
            urls)
        self.assertIn(
            "https://github.com/Kunal650/captain650-swarm/issues/1",
            urls)

    def test_no_javascript_or_external_assets(self):
        lowered = self.page.lower()
        for marker in ("<script", "<link", "<img", "<iframe",
                       "url(", "@import", "src="):
            self.assertNotIn(marker, lowered)

    def test_accessible_semantic_structure(self):
        for marker in ('<html lang="en">', 'name="viewport"',
                       'class="skip" href="#main"', '<main id="main">',
                       'aria-label="Page sections"',
                       'aria-labelledby="offers-h"',
                       'aria-labelledby="sample-audit-h"',
                       'aria-labelledby="board-h"',
                       'aria-labelledby="ledger-h"',
                       "<caption>", 'scope="col"',
                       "a:focus-visible",
                       "prefers-color-scheme:dark"):
            self.assertIn(marker, self.page)

    def test_sister_project_cross_link_is_separate(self):
        self.assertIn("Captain650 Janata", self.page)
        self.assertIn("separate open-source project", self.page)
        self.assertIn("its own repo", self.page)

    def test_regeneration_is_deterministic(self):
        self.assertEqual(render_root(), self.page)

    def test_missing_sample_audit_degrades_honestly(self):
        with tempfile.TemporaryDirectory() as d:
            page = render_dashboard(
                ledger=str(ROOT / "transparency/ledger.jsonl"),
                board=str(ROOT / "board/tasks.json"),
                registry=str(ROOT / "registry/workers.json"),
                templates=str(ROOT / "templates/tasks.json"),
                offers=str(ROOT / "commerce/offers.json"),
                revenue=str(ROOT / "commerce/revenue-ledger.json"),
                sample_audit=str(Path(d) / "missing.json"))
        self.assertIn("sample unavailable", page)
        self.assertIn("10,000 deterministic lightweight agents", page)

    def test_write_dashboard_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "index.html"
            written = write_dashboard(
                str(out),
                ledger=str(ROOT / "transparency/ledger.jsonl"),
                board=str(ROOT / "board/tasks.json"),
                registry=str(ROOT / "registry/workers.json"),
                templates=str(ROOT / "templates/tasks.json"),
                offers=str(ROOT / "commerce/offers.json"),
                revenue=str(ROOT / "commerce/revenue-ledger.json"),
                sample_audit=str(ROOT / "docs/sample-audit.json"))
            self.assertEqual(written, str(out))
            self.assertEqual(out.read_text(encoding="utf-8"), self.page)


if __name__ == "__main__":
    unittest.main()
