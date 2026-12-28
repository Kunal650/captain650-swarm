"""v1.8 audit renderings: HTML report, SVG badge, SARIF export."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from swarm650.audit_render import (audit_to_sarif,
                                   render_audit_badge,
                                   render_audit_html)
from swarm650.cli import main as cli_main
from swarm650.target_audit import run_target_audit

# Built at runtime so this file contains no secret-shaped literal.
PLANTED = "sk-" + "Zq9" * 10
XSS = "<script>alert(1)"  # no slash: usable as a path component


def _report(base, name="agent"):
    root = Path(base) / name
    root.mkdir(parents=True)
    (root / "main.py").write_text("print('hi')\n")
    return run_target_audit(str(root))


class AuditRenderTests(unittest.TestCase):
    def test_html_standalone_accessible_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            report = _report(d)
            page = render_audit_html(report)
            self.assertEqual(page, render_audit_html(report))
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertIn('<html lang="en">', page)
        self.assertIn("<caption>", page)
        self.assertIn('scope="col"', page)
        self.assertIn(report["verdict"], page)
        self.assertIn(report["report_sha256"], page)
        self.assertIn("not a security certification", page)
        self.assertNotIn("<script", page.lower())
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("src=", page)

    def test_html_escapes_malicious_names_and_content(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / XSS
            root.mkdir()
            (root / f"{XSS}.py").write_text(
                f"KEY = '{PLANTED}'  # {XSS}\n")
            (root / ".env").write_text("TOKEN=x\n")
            report = run_target_audit(str(root))
            page = render_audit_html(report)
            badge = render_audit_badge(report)
            sarif = json.dumps(audit_to_sarif(report))
        self.assertEqual(report["verdict"], "fail")
        self.assertNotIn(XSS, page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script", page.lower())
        self.assertNotIn(PLANTED, page)
        self.assertNotIn(PLANTED, badge)
        self.assertNotIn(PLANTED, sarif)

    def test_badge_deterministic_and_no_overclaim(self):
        with tempfile.TemporaryDirectory() as d:
            report = _report(d)
            badge = render_audit_badge(report)
            self.assertEqual(badge, render_audit_badge(report))
        root = ET.fromstring(badge)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("transparency scan", badge)
        self.assertIn(report["verdict"], badge)
        self.assertIn(f"{report['summary']['pass']} pass", badge)
        for claim in ("certified", "secure", "safe", "approved"):
            self.assertNotIn(claim, badge.lower())

    def test_sarif_structure_and_locations(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "agent"
            root.mkdir()
            (root / "config.py").write_text(
                f"KEY = '{PLANTED}'\n")
            (root / ".env").write_text("TOKEN=x\n")
            report = run_target_audit(str(root))
            sarif = audit_to_sarif(report)
            self.assertEqual(sarif, audit_to_sarif(report))
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertIn("sarif-2.1.0", sarif["$schema"])
        run = sarif["runs"][0]
        driver = run["tool"]["driver"]
        self.assertEqual(len(driver["rules"]),
                         report["summary"]["total"])
        rule_ids = {r["id"] for r in driver["rules"]}
        results = run["results"]
        self.assertEqual(
            len(results),
            report["summary"]["fail"]
            + report["summary"]["known_gaps"])
        for result in results:
            self.assertIn(result["ruleId"], rule_ids)
            self.assertIn(result["level"],
                          ("error", "warning", "note"))
            self.assertIn(result["kind"], ("fail", "review"))
            self.assertTrue(result["message"]["text"])
        secrets = [r for r in results
                   if r["ruleId"] == "target-secrets"][0]
        self.assertEqual(secrets["level"], "error")
        location = secrets["locations"][0]["physicalLocation"]
        self.assertEqual(
            location["artifactLocation"]["uri"], "config.py")
        self.assertEqual(location["region"]["startLine"], 1)
        env = [r for r in results
               if r["ruleId"] == "target-env-files"][0]
        self.assertEqual(
            env["locations"][0]["physicalLocation"]
            ["artifactLocation"]["uri"], ".env")
        self.assertEqual(run["properties"]["verdict"], "fail")

    def test_sarif_clean_report_has_no_results(self):
        report = run_target_audit(
            str(Path(__file__).resolve().parents[1]))
        sarif = audit_to_sarif(report)
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(sarif["runs"][0]["results"], [])

    def test_cli_formats_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "agent"
            root.mkdir()
            (root / "main.py").write_text("print('hi')\n")
            for flag, needle in (("--html", "<!doctype html>"),
                                 ("--badge", "<svg"),
                                 ("--sarif", '"2.1.0"')):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = cli_main(["audit", "--target", str(root),
                                     flag])
                self.assertEqual(code, 0, flag)
                self.assertIn(needle, out.getvalue())
            (root / "config.py").write_text(
                f"KEY = '{PLANTED}'\n")
            for flag in ("--html", "--badge", "--sarif"):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = cli_main(["audit", "--target", str(root),
                                     flag])
                self.assertEqual(code, 1, flag)
                self.assertNotIn(PLANTED, out.getvalue())
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    cli_main(["audit", "--target", str(root),
                              "--html", "--badge"])
            self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
