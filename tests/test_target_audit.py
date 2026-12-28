"""v1.7 target audit (free Transparency Scan on any directory)."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from swarm650.audit import verify_audit_report
from swarm650.cli import main as cli_main
from swarm650.target_audit import (render_target_audit_markdown,
                                   run_target_audit)

ROOT = Path(__file__).resolve().parents[1]
# Built at runtime so this file itself contains no secret-shaped
# literal for the scanner (or GitHub) to flag.
PLANTED = "sk-" + "Zq9" * 10


def _by_id(report):
    return {f["id"]: f for f in report["findings"]}


def _clean_repo(base):
    root = Path(base)
    (root / "README.md").write_text("# Agent\nSystem prompt in "
                                    "prompts/. Budget cap and rate "
                                    "limit enforced. Human approval "
                                    "before sending.\n")
    (root / "LICENSE").write_text("MIT\n")
    (root / "SECURITY.md").write_text("Report privately.\n")
    (root / "CONTRIBUTING.md").write_text("PRs welcome.\n")
    (root / "CHANGELOG.md").write_text("## 1.0\n")
    (root / "pyproject.toml").write_text("[project]\nname='x'\n")
    (root / ".env.example").write_text("API_KEY=\n")
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "ci.yml").write_text(
        "name: CI\n")
    (root / "tests").mkdir()
    (root / "tests" / "test_agent.py").write_text(
        "def test_ok():\n    assert True\n")
    (root / "agent.py").write_text(
        "SYSTEM_PROMPT = 'be helpful'\n"
        "tools = [{'name': 'search'}]\n")
    return root


class TargetAuditTests(unittest.TestCase):
    def test_clean_repo_passes(self):
        with tempfile.TemporaryDirectory() as d:
            report = run_target_audit(str(_clean_repo(d)))
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["summary"]["fail"], 0)
        self.assertEqual(report["summary"]["known_gaps"], 0)
        self.assertTrue(verify_audit_report(report))
        self.assertEqual(report["methodology"]["network_calls"], 0)
        self.assertFalse(
            report["methodology"]["executes_target_code"])

    def test_planted_secret_fails_and_value_never_echoed(self):
        with tempfile.TemporaryDirectory() as d:
            root = _clean_repo(d)
            (root / "config.py").write_text(
                f"KEY = '{PLANTED}'\n")
            (root / ".env").write_text("TOKEN=whatever\n")
            report = run_target_audit(str(root))
            markdown = render_target_audit_markdown(report)
        self.assertEqual(report["verdict"], "fail")
        findings = _by_id(report)
        self.assertEqual(findings["target-secrets"]["status"],
                         "fail")
        hits = findings["target-secrets"]["observed"]["hits"]
        self.assertEqual(hits, [{"file": "config.py", "line": 1,
                                 "kind": "openai-style-key"}])
        self.assertEqual(findings["target-env-files"]["status"],
                         "fail")
        self.assertNotIn(PLANTED, json.dumps(report))
        self.assertNotIn(PLANTED, markdown)

    def test_missing_everything_is_gaps_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "main.py").write_text("print('hi')\n")
            report = run_target_audit(d)
        self.assertEqual(report["verdict"], "pass-with-known-gaps")
        self.assertGreaterEqual(report["summary"]["known_gaps"], 8)
        findings = _by_id(report)
        self.assertEqual(
            findings["target-docs"]["observed"]["missing"],
            ["contributing", "license", "readme",
             "security_policy"])
        self.assertEqual(findings["target-ci"]["status"],
                         "known-gap")
        self.assertEqual(findings["target-tests"]["status"],
                         "known-gap")
        self.assertTrue(verify_audit_report(report))

    def test_symlink_escape_never_followed(self):
        with tempfile.TemporaryDirectory() as d, \
                tempfile.TemporaryDirectory() as outside:
            root = _clean_repo(d)
            secret_file = Path(outside) / "outside.py"
            secret_file.write_text(f"KEY = '{PLANTED}'\n")
            try:
                os.symlink(secret_file, root / "linked.py")
                os.symlink(outside, root / "linked-dir")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            report = run_target_audit(str(root))
        findings = _by_id(report)
        self.assertEqual(findings["target-secrets"]["status"],
                         "pass")
        skipped = findings["target-scan-coverage"]["observed"][
            "skipped_symlinks"]
        self.assertIn("linked.py", skipped)
        self.assertIn("linked-dir", skipped)
        self.assertNotIn(PLANTED, json.dumps(report))

    def test_deterministic_and_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            root = str(_clean_repo(d))
            first = run_target_audit(root)
            second = run_target_audit(root)
            self.assertEqual(json.dumps(first, sort_keys=True),
                             json.dumps(second, sort_keys=True))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli_main(["audit", "--target", root])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out.getvalue())["verdict"],
                             "pass")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli_main(["audit", "--target", root,
                                 "--markdown"])
            self.assertEqual(code, 0)
            self.assertIn("# Free Transparency Scan",
                          out.getvalue())
            (Path(root) / "config.py").write_text(
                f"KEY = '{PLANTED}'\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli_main(["audit", "--target", root])
            self.assertEqual(code, 1)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli_main(["audit", "--target",
                             "/nonexistent-dir-xyz"])
        self.assertEqual(code, 2)
        with self.assertRaises(ValueError):
            run_target_audit("/nonexistent-dir-xyz")

    def test_swarm_itself_passes_target_audit(self):
        report = run_target_audit(str(ROOT))
        self.assertEqual(report["verdict"], "pass", report["summary"])
        self.assertEqual(report["summary"]["pass"],
                         report["summary"]["total"])


if __name__ == "__main__":
    unittest.main()
