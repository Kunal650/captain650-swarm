import copy
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650.cli import main
from swarm650.intake import (INTAKE_FORMAT, INTAKE_SUMMARY_FORMAT,
                             intake_hash, intake_template,
                             summarize_intake, validate_intake)

ROOT = Path(__file__).resolve().parent.parent
OFFERS = ROOT / "commerce" / "offers.json"


def filled(**overrides):
    intake = intake_template()
    intake.update({
        "requested_offer": "not-sure",
        "intent": "assess-transparency",
        "currency": "INR",
        "workflows": 1,
        "material_available": ["architecture-doc"],
        "records_today": "custom-logs",
        "budget_controls": "manual",
        "timeline": "this-month",
        "goal_summary": "Support agents answer tickets; we "
                        "cannot prove what each run cost.",
    })
    intake.update(overrides)
    return intake


class IntakeValidationTests(unittest.TestCase):
    def test_template_validates_and_suggests_free_scan(self):
        summary = summarize_intake(intake_template(), OFFERS)
        self.assertEqual(summary["format"], INTAKE_SUMMARY_FORMAT)
        self.assertTrue(summary["valid"])
        self.assertEqual(summary["suggested_offer"], "free-scan")
        self.assertEqual(summary["quote_inputs"]["total"], 0)

    def test_suggestion_is_deterministic_with_hash(self):
        intake = filled()
        first = summarize_intake(copy.deepcopy(intake), OFFERS)
        second = summarize_intake(copy.deepcopy(intake), OFFERS)
        self.assertEqual(first, second)
        self.assertEqual(first["intake_sha256"],
                         intake_hash(intake))
        self.assertEqual(first["suggested_offer"],
                         "agent-audit-starter")
        self.assertEqual(first["quote_inputs"]["total"], 4999)
        self.assertIn("commerce quote --offer agent-audit-starter",
                      first["quote_inputs"]["command"])

    def test_suggestion_rules_by_intent_and_scope(self):
        cases = [
            ({"intent": "produce-deliverable", "workflows": 2},
             "swarm-work-pack", 2, 19998),
            ({"intent": "ongoing-assurance"},
             "assurance-retainer", 1, 24999),
            ({"workflows": 4}, "transparency-audit-pro", 2, 99998),
            ({"workflows": 3, "currency": "USD"},
             "transparency-audit-pro", 1, 999),
            ({"material_available": ["none-yet"],
              "records_today": "custom-logs"}, "free-scan", 1, 0),
        ]
        for overrides, offer, quantity, total in cases:
            with self.subTest(overrides=overrides):
                summary = summarize_intake(filled(**overrides),
                                           OFFERS)
                self.assertEqual(summary["suggested_offer"], offer)
                self.assertEqual(
                    summary["quote_inputs"]["quantity"], quantity)
                self.assertEqual(summary["quote_inputs"]["total"],
                                 total)
                self.assertTrue(summary["suggestion_reasons"])

    def test_requested_offer_is_kept_and_sized(self):
        summary = summarize_intake(
            filled(requested_offer="agent-audit-starter",
                   workflows=3), OFFERS)
        self.assertEqual(summary["suggested_offer"],
                         "agent-audit-starter")
        self.assertEqual(summary["quote_inputs"]["quantity"], 3)
        self.assertEqual(summary["quote_inputs"]["total"], 14997)

    def test_warnings_for_readiness_and_timeline(self):
        summary = summarize_intake(
            filled(material_available=["none-yet"],
                   records_today="none", timeline="urgent",
                   requested_offer="transparency-audit-pro"),
            OFFERS)
        self.assertFalse(summary["readiness"]["material_ready"])
        warnings = " ".join(summary["readiness"]["warnings"])
        self.assertIn("no material ready", warnings)
        self.assertIn("urgent", warnings)
        self.assertIn("no decision/cost records", warnings)

    def test_secret_and_pii_fields_rejected(self):
        for field, value in [("api_key", "x"), ("email", "a@b.co"),
                             ("customer_name", "Someone"),
                             ("phone", "123")]:
            intake = filled()
            intake[field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    validate_intake(intake)

    def test_secret_and_pii_values_rejected(self):
        bad_summaries = [
            "Reach us at founder@example.com for details.",
            "Call 98765 43210 to discuss the audit.",
            "Our key is sk-1234567890abcdefghij please use it.",
            "token=supersecretvalue in the config.",
        ]
        for text in bad_summaries:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    validate_intake(filled(goal_summary=text))

    def test_malformed_intakes_rejected(self):
        cases = [
            {"format": "other/1"},
            {"requested_offer": "github-sponsors"},
            {"requested_offer": "everything"},
            {"intent": "spy"},
            {"currency": "EUR"},
            {"workflows": 0},
            {"workflows": 11},
            {"workflows": True},
            {"team_size": "huge"},
            {"agent_stack": []},
            {"agent_stack": ["none-yet", "crewai"]},
            {"material_available": ["none-yet", "public-repo"]},
            {"goal_summary": ""},
            {"goal_summary": "x" * 501},
            {"constraints": ["x"] * 6},
            {"acknowledgements": {
                "nothing_sensitive_shared": False,
                "understand_issue_is_public": True}},
            {"acknowledgements": {
                "nothing_sensitive_shared": True}},
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    validate_intake(filled(**overrides))
        intake = filled()
        del intake["timeline"]
        with self.assertRaises(ValueError):
            validate_intake(intake)
        with self.assertRaises(ValueError):
            validate_intake(["not", "an", "object"])

    def test_issue_template_mirrors_fields_and_warns(self):
        template = (ROOT / ".github" / "ISSUE_TEMPLATE" /
                    "audit_work_pack_request.md").read_text(
                        encoding="utf-8")
        for needle in ("PUBLIC", "NEVER post", "credentials",
                       "customer data", INTAKE_FORMAT,
                       "nothing_sensitive_shared",
                       "understand_issue_is_public",
                       "intake validate", "docs/RUNBOOK.md"):
            self.assertIn(needle, template)
        # The JSON example inside the template must itself
        # validate, so the two doors cannot drift apart.
        block = template.split("```json", 1)[1].split("```", 1)[0]
        example = json.loads(block)
        validate_intake(example)
        summary = summarize_intake(example, OFFERS)
        self.assertEqual(summary["suggested_offer"], "free-scan")

    def test_runbook_covers_flow_and_never_promises(self):
        runbook = (ROOT / "docs" / "RUNBOOK.md").read_text(
            encoding="utf-8")
        for needle in ("intake validate", "commerce quote",
                       "orders record", "--to paid",
                       "--to delivered", "--to refunded",
                       "commerce revenue", "salted",
                       "never from a screenshot",
                       "What never to promise",
                       "No guaranteed income",
                       "not a security certification"):
            self.assertIn(needle, runbook)


class IntakeCliTests(unittest.TestCase):
    def run_cli(self, argv, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        old_stdin = __import__("sys").stdin
        try:
            __import__("sys").stdin = io.StringIO(stdin)
            with redirect_stdout(out), redirect_stderr(err):
                code = main(argv)
        finally:
            __import__("sys").stdin = old_stdin
        return code, out.getvalue(), err.getvalue()

    def test_cli_template_then_validate_stdin(self):
        code, out, _ = self.run_cli(["intake", "template"])
        self.assertEqual(code, 0)
        template = json.loads(out)
        self.assertEqual(template["format"], INTAKE_FORMAT)
        code, out, _ = self.run_cli(
            ["intake", "validate", "--record", "-",
             "--offers", str(OFFERS)], stdin=json.dumps(filled()))
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual(summary["suggested_offer"],
                         "agent-audit-starter")

    def test_cli_rejects_bad_intake_exit_2(self):
        bad = filled()
        bad["email"] = "founder@example.com"
        code, _, err = self.run_cli(
            ["intake", "validate", "--record", "-",
             "--offers", str(OFFERS)], stdin=json.dumps(bad))
        self.assertEqual(code, 2)
        self.assertIn("error", json.loads(err))
        code, _, err = self.run_cli(
            ["intake", "validate", "--record", "-"],
            stdin="not json")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", json.loads(err)["error"])


if __name__ == "__main__":
    unittest.main()
