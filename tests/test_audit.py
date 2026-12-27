"""v1.3 sample/self-audit report tests."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from swarm650.audit import (AUDIT_FORMAT, render_audit_markdown,
                            report_hash, run_audit, verify_audit_report)
from swarm650.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_IDS = [
    "roster-determinism", "ledger-chain", "release-manifest",
    "budget-caps", "vote-integrity", "adversarial-simulation",
    "registry-and-templates", "offers-quotes-revenue",
    "reputation-replay", "public-export", "gap-ci-not-running",
    "gap-dashboard-not-published", "gap-no-identity-signing-key",
    "gap-self-asserted-votes",
]


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _by_id(report):
    return {f["id"]: f for f in report["findings"]}


class AuditTests(unittest.TestCase):
    def test_report_structure_known_gaps_and_hash(self):
        report = run_audit(root=str(ROOT), agents=1000)
        self.assertEqual(report["format"], AUDIT_FORMAT)
        self.assertEqual([f["id"] for f in report["findings"]],
                         EXPECTED_IDS)
        for finding in report["findings"]:
            self.assertIn(finding["status"],
                          ("pass", "fail", "known-gap"))
            self.assertIn(finding["severity"],
                          ("info", "low", "medium", "high"))
            self.assertTrue(finding["evidence_command"])
            self.assertTrue(finding["recommendation"])
        findings = _by_id(report)
        # CI/Pages are pass findings since v1.6.0, with the
        # offline limit stated: live status is maintainer-
        # reported, never claimed as verified by this tool.
        # Mid-development the manifest is stale, so the CI
        # finding may still be a known gap until the release
        # is regenerated; on the released tree it passes.
        ci = findings["gap-ci-not-running"]
        self.assertIn(ci["status"], ("pass", "known-gap"))
        self.assertTrue(ci["observed"]["workflow_file_present"])
        self.assertEqual(
            ci["observed"]["actions_url"],
            "https://github.com/Kunal650/captain650-swarm/actions")
        self.assertIn("no network call", ci["observed"]["note"])
        pages = findings["gap-dashboard-not-published"]
        self.assertEqual(pages["status"], "pass")
        self.assertEqual(
            pages["observed"]["public_url"],
            "https://kunal650.github.io/captain650-swarm/")
        self.assertIn("maintainer-reported",
                      pages["observed"]["note"])
        # Remaining known gaps are stated, never hidden.
        self.assertEqual(
            findings["gap-no-identity-signing-key"]["status"],
            "known-gap")
        self.assertEqual(
            findings["gap-self-asserted-votes"]["status"],
            "known-gap")
        # Core properties hold on the real tree. The only finding
        # allowed to fail mid-development is the release manifest
        # (files changed since the last anchored release); on a
        # released tree the verdict is pass-with-known-gaps.
        failed = [f["id"] for f in report["findings"]
                  if f["status"] == "fail"]
        self.assertTrue(set(failed) <= {"release-manifest"}, failed)
        if not failed:
            self.assertEqual(report["verdict"],
                             "pass-with-known-gaps")
            self.assertEqual(report["summary"]["known_gaps"], 2)
            self.assertEqual(report["summary"]["pass"], 12)
        self.assertTrue(findings["budget-caps"]["observed"]
                        ["workers_excluded_from_voters"])
        self.assertEqual(findings["offers-quotes-revenue"]
                         ["observed"]["orders"], 0)
        self.assertTrue(verify_audit_report(report))
        self.assertEqual(report["report_sha256"],
                         report_hash(report))
        self.assertEqual(report["methodology"]["network_calls"], 0)
        self.assertFalse(
            report["methodology"]["writes_to_public_state"])

    def test_deterministic_for_a_tree(self):
        first = run_audit(root=str(ROOT), agents=1000)
        second = run_audit(root=str(ROOT), agents=1000)
        self.assertEqual(json.dumps(first, sort_keys=True),
                         json.dumps(second, sort_keys=True))

    def test_does_not_modify_public_state(self):
        ledger = ROOT / "transparency" / "ledger.jsonl"
        board = ROOT / "board" / "tasks.json"
        before = (_digest(ledger), _digest(board))
        run_audit(root=str(ROOT), agents=1000)
        self.assertEqual(before, (_digest(ledger), _digest(board)))

    def test_tampered_ledger_fails_the_audit(self):
        with tempfile.TemporaryDirectory() as d:
            tampered = Path(d) / "ledger.jsonl"
            lines = (ROOT / "transparency" / "ledger.jsonl") \
                .read_text(encoding="utf-8").splitlines()
            entry = json.loads(lines[2])
            entry["data"]["goal"] = "tampered goal"
            lines[2] = json.dumps(entry, sort_keys=True)
            tampered.write_text("\n".join(lines) + "\n",
                                encoding="utf-8")
            report = run_audit(root=str(ROOT), agents=1000,
                               ledger=str(tampered))
        findings = _by_id(report)
        self.assertEqual(findings["ledger-chain"]["status"], "fail")
        self.assertFalse(findings["ledger-chain"]["observed"]
                         ["valid"])
        self.assertEqual(report["verdict"], "fail")

    def test_missing_tree_fails_gracefully(self):
        with tempfile.TemporaryDirectory() as d:
            report = run_audit(root=d, agents=1000)
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual([f["id"] for f in report["findings"]],
                         EXPECTED_IDS)
        self.assertGreater(report["summary"]["fail"], 0)
        self.assertTrue(verify_audit_report(report))

    def test_markdown_rendering(self):
        report = run_audit(root=str(ROOT), agents=1000)
        markdown = render_audit_markdown(report)
        self.assertIn("Sample Agent Audit", markdown)
        self.assertIn("self-audit", markdown)
        self.assertIn("No client is involved or invented", markdown)
        self.assertIn(report["report_sha256"], markdown)
        for finding in report["findings"]:
            self.assertIn(finding["id"], markdown)
            self.assertIn(finding["evidence_command"], markdown)
        self.assertEqual(markdown, render_audit_markdown(report))

    def test_cli_json_markdown_and_exit_codes(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main(["audit", "--root", str(ROOT),
                             "--agents", "1000"])
        report = json.loads(out.getvalue())
        self.assertEqual(report["format"], AUDIT_FORMAT)
        # 0 on a released tree; 1 only if a finding failed (the
        # manifest, mid-development). Never a crash.
        self.assertIn(code, (0, 1))
        self.assertEqual(code == 1, report["verdict"] == "fail")

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main(["audit", "--root", str(ROOT),
                             "--agents", "1000", "--markdown"])
        self.assertIn(code, (0, 1))
        self.assertIn("# Sample Agent Audit", out.getvalue())

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli_main(["audit", "--agents", "10"])
        self.assertEqual(code, 2)
        self.assertIn("error", json.loads(err.getvalue()))
        with self.assertRaises(ValueError):
            run_audit(agents=10)

    def test_report_hash_detects_tampering(self):
        report = run_audit(root=str(ROOT), agents=1000)
        self.assertTrue(verify_audit_report(report))
        report["verdict"] = "pass"
        self.assertFalse(verify_audit_report(report))

    def test_shipped_sample_report_is_consistent(self):
        sample = json.loads(
            (ROOT / "docs" / "sample-audit.json")
            .read_text(encoding="utf-8"))
        self.assertTrue(verify_audit_report(sample))
        self.assertEqual(sample["verdict"], "pass-with-known-gaps")
        self.assertEqual(sample["summary"],
                         {"total": 14, "pass": 12, "fail": 0,
                          "known_gaps": 2,
                          "open_by_severity": {"low": 2,
                                               "medium": 0,
                                               "high": 0}})
        self.assertEqual([f["id"] for f in sample["findings"]],
                         EXPECTED_IDS)
        self.assertEqual(sample["subject"]["agents_audited"], 10000)
        markdown = (ROOT / "docs" / "SAMPLE_AUDIT.md") \
            .read_text(encoding="utf-8")
        self.assertIn(sample["report_sha256"], markdown)
        self.assertIn("known-gap", markdown)
        self.assertEqual(markdown, render_audit_markdown(sample))


if __name__ == "__main__":
    unittest.main()
