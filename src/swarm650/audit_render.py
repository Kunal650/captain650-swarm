"""Client-deliverable renderings of an audit report (v1.8).

Three additive renderings of the same report dict produced by
``swarm650.audit.run_audit`` (sample self-audit) or
``swarm650.target_audit.run_target_audit`` (free Transparency Scan):

- ``render_audit_html`` — a standalone, accessible HTML report a
  client can open or forward: inline CSS only, no JavaScript, no
  external assets or trackers. Every report-derived string is
  HTML-escaped, so a hostile directory name or file path in the
  scanned tree cannot inject markup into the deliverable.
- ``render_audit_badge`` — a shields-style SVG badge for a README.
  It states the scan verdict and counts and nothing more: a
  transparency scan is advisory, so the badge never says
  "certified", "secure" or anything the scan cannot prove.
- ``audit_to_sarif`` — SARIF 2.1.0 for the GitHub Security tab
  (upload with ``github/codeql-action/upload-sarif`` or any SARIF
  consumer). Only non-pass findings become results; locations are
  ``file:line`` where the scan observed one. Secret values are
  never in the report, so they cannot be in the SARIF either.

All three are deterministic for a given report: no timestamps, no
machine fields, sorted/stable ordering. Honest scope is carried in
every rendering: advisory pattern scan, not a security
certification; mentions prove vocabulary, not enforcement.
"""
import html
import json

from . import __version__

SARIF_VERSION = "2.1.0"
SARIF_SCHEMA = ("https://json.schemastore.org/"
                "sarif-2.1.0.json")
TOOL_NAME = "Captain650 Swarm Transparency Scan"
TOOL_URI = "https://github.com/Kunal650/captain650-swarm"

_LIMITS = (
    "Advisory only — not a security certification and not a "
    "pentest. This report proves what was present or absent in "
    "the scanned material at scan time, within the stated caps. "
    "It does not prove the agent is safe, that mentioned controls "
    "are enforced, or that unscanned material (skipped dirs, "
    "symlinks, truncated files, hosted config) is clean. Secret "
    "values are never copied into this report; locations and "
    "pattern kinds only.")

_VERDICT_COLORS = {"pass": "#2e7d32",
                   "pass-with-known-gaps": "#9a6b00",
                   "fail": "#c62828"}
_SARIF_LEVELS = {"high": "error", "medium": "warning",
                 "low": "note", "info": "note"}


def _esc(value):
    return html.escape(str(value), quote=True)


def render_audit_html(report) -> str:
    """Standalone accessible HTML rendering of an audit report."""
    subject = report.get("subject", {})
    summary = report["summary"]
    verdict = report["verdict"]
    name = subject.get("name", "audit subject")
    severity = summary.get("open_by_severity", {})
    rows = []
    details = []
    for i, finding in enumerate(report["findings"], 1):
        rows.append(
            "<tr>"
            f"<td>{i}</td>"
            f"<td>{_esc(finding['title'])} "
            f"(<span class=\"mono\">{_esc(finding['id'])}</span>)</td>"
            f"<td class=\"status-{_esc(finding['status'])}\">"
            f"{_esc(finding['status'])}</td>"
            f"<td>{_esc(finding['severity'])}</td>"
            "</tr>")
        observed = json.dumps(finding["observed"], sort_keys=True,
                              indent=2)
        details.append(
            f"<section aria-labelledby=\"finding-{i}\">"
            f"<h3 id=\"finding-{i}\">{i}. "
            f"{_esc(finding['title'])}</h3>"
            f"<p>Status: <strong>{_esc(finding['status'])}</strong>"
            f" · severity {_esc(finding['severity'])}</p>"
            f"<p>Evidence: <span class=\"mono\">"
            f"{_esc(finding['evidence_command'])}</span></p>"
            f"<p>Observed:</p><pre><code>{_esc(observed)}</code></pre>"
            f"<p>Recommendation: "
            f"{_esc(finding['recommendation'])}</p>"
            "</section>")
    subject_note = subject.get("note", "")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Transparency Scan — {_esc(name)}: {_esc(verdict)}</title>
<style>
:root{{--bg:#ffffff;--fg:#17202a;--muted:#3d4a57;--card:#f4f7fa;--border:#8a99a8;--code:#eef2f6;--pass:#1b5e20;--gap:#7a5200;--fail:#b71c1c}}
@media (prefers-color-scheme:dark){{:root{{--bg:#10161d;--fg:#eef3f8;--muted:#c3d0dd;--card:#18222d;--border:#5b6b7a;--code:#1c2836;--pass:#81c784;--gap:#ffca28;--fail:#ef9a9a}}}}
*{{box-sizing:border-box}}
body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0 auto;max-width:920px;padding:0 1rem 3rem;line-height:1.55;background:var(--bg);color:var(--fg)}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.92em;overflow-wrap:anywhere}}
.verdict{{border:2px solid var(--border);border-radius:.5rem;padding:1rem;background:var(--card)}}
table{{border-collapse:collapse;width:100%}}
caption{{text-align:left;font-weight:600;padding:.5rem 0}}
th,td{{border:1px solid var(--border);padding:.4rem .6rem;text-align:left;vertical-align:top}}
pre{{background:var(--code);border:1px solid var(--border);border-radius:.4rem;padding:.75rem;overflow-x:auto}}
.status-pass{{color:var(--pass);font-weight:600}}
.status-known-gap{{color:var(--gap);font-weight:600}}
.status-fail{{color:var(--fail);font-weight:700}}
footer{{color:var(--muted);border-top:1px solid var(--border);margin-top:2rem;padding-top:1rem}}
</style>
</head>
<body>
<header>
<h1>Free Transparency Scan — {_esc(name)}</h1>
<p>{_esc(subject.get('kind', 'audit'))} · report format
<span class="mono">{_esc(report['format'])}</span> ·
version {_esc(report['version'])}</p>
</header>
<main>
<section class="verdict" aria-labelledby="verdict-heading">
<h2 id="verdict-heading">Verdict: {_esc(verdict)}</h2>
<p>{summary['pass']} pass, {summary['fail']} fail,
{summary['known_gaps']} known gaps of {summary['total']} findings.
Open by severity: high {severity.get('high', 0)},
medium {severity.get('medium', 0)}, low {severity.get('low', 0)}.</p>
<p>Report SHA-256: <span class="mono">{_esc(report['report_sha256'])}</span>
(canonical JSON, hash field excluded — recompute it yourself).</p>
</section>
<section aria-labelledby="findings-heading">
<h2 id="findings-heading">Findings</h2>
<table>
<caption>All findings with status and severity</caption>
<thead><tr><th scope="col">#</th><th scope="col">Finding</th><th scope="col">Status</th><th scope="col">Severity</th></tr></thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
</section>
<section aria-labelledby="evidence-heading">
<h2 id="evidence-heading">Evidence and recommendations</h2>
{''.join(details)}
</section>
<section aria-labelledby="limits-heading">
<h2 id="limits-heading">What this scan does and does not prove</h2>
<p>{_esc(_LIMITS)}</p>
<p>{_esc(subject_note)}</p>
</section>
</main>
<footer>
<p>Generated by Captain650 Swarm <span class="mono">audit --html</span>.
Standalone file: inline CSS only, no JavaScript, no external
assets or trackers. Deterministic for a given tree.</p>
</footer>
</body>
</html>
"""


def render_audit_badge(report) -> str:
    """Shields-style SVG badge stating verdict and counts only.

    Deliberately no overclaim: the label is "transparency scan"
    and the message is the verdict plus pass/gap/fail counts —
    never "certified" or "secure".
    """
    summary = report["summary"]
    verdict = report["verdict"]
    label = "transparency scan"
    message = (f"{verdict} · {summary['pass']} pass · "
               f"{summary['known_gaps']} gaps · "
               f"{summary['fail']} fail")
    color = _VERDICT_COLORS.get(verdict, "#555555")
    # Deterministic text metrics: 6px per char at 11px Verdana-ish,
    # 10px padding per side. Slightly generous so text never clips.
    label_w = 6 * len(label) + 10
    message_w = 6 * len(message) + 10
    width = label_w + message_w
    label_x = label_w // 2
    message_x = label_w + message_w // 2
    aria = f"{label}: {message}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="20" role="img" aria-label="{_esc(aria)}">'
        f"<title>{_esc(aria)}</title>"
        f'<rect width="{label_w}" height="20" fill="#555555"/>'
        f'<rect x="{label_w}" width="{message_w}" height="20" '
        f'fill="{color}"/>'
        '<g fill="#ffffff" text-anchor="middle" '
        'font-family="Verdana,Geneva,sans-serif" font-size="11">'
        f'<text x="{label_x}" y="14">{_esc(label)}</text>'
        f'<text x="{message_x}" y="14">{_esc(message)}</text>'
        "</g></svg>\n")


def _locations(finding):
    """SARIF locations from observed file:line evidence, if any."""
    observed = finding.get("observed", {})
    locations = []

    def add(uri, line=None):
        location = {"physicalLocation": {
            "artifactLocation": {"uri": str(uri)}}}
        if isinstance(line, int) and line >= 1:
            location["physicalLocation"]["region"] = {
                "startLine": line}
        locations.append(location)

    for hit in observed.get("hits", []) or []:
        if isinstance(hit, dict) and hit.get("file"):
            add(hit["file"], hit.get("line"))
    for key in ("env_files",):
        for uri in observed.get(key, []) or []:
            add(uri)
    for binary in observed.get("large_binaries", []) or []:
        if isinstance(binary, dict) and binary.get("file"):
            add(binary["file"])
    return locations


def audit_to_sarif(report) -> dict:
    """SARIF 2.1.0 log for the GitHub Security tab.

    Rules describe every finding; results are the non-pass
    findings only (pass is not an alert). No secret values exist
    in the report, so none can appear here.
    """
    rules = []
    results = []
    for finding in report["findings"]:
        rules.append({
            "id": finding["id"],
            "name": finding["id"],
            "shortDescription": {"text": finding["title"]},
            "fullDescription": {
                "text": finding["recommendation"]},
            "help": {"text": finding["recommendation"]},
            "defaultConfiguration": {
                "level": _SARIF_LEVELS.get(finding["severity"],
                                           "note")},
            "properties": {"status": finding["status"],
                           "severity": finding["severity"],
                           "tags": ["transparency-scan"]},
        })
        if finding["status"] == "pass":
            continue
        result = {
            "ruleId": finding["id"],
            "kind": "fail" if finding["status"] == "fail"
                    else "review",
            "level": _SARIF_LEVELS.get(finding["severity"],
                                       "note"),
            "message": {"text": (
                f"{finding['title']}: {finding['status']} "
                f"(severity {finding['severity']}). "
                f"{finding['recommendation']}")},
            "partialFingerprints": {
                "captain650ReportSha256/v1":
                    report["report_sha256"],
                "captain650Finding/v1": finding["id"],
            },
            "properties": {"status": finding["status"],
                           "severity": finding["severity"],
                           "observed": finding["observed"]},
        }
        locations = _locations(finding)
        if locations:
            result["locations"] = locations
        results.append(result)
    return {
        "$schema": SARIF_SCHEMA,
        "version": SARIF_VERSION,
        "runs": [{
            "tool": {"driver": {
                "name": TOOL_NAME,
                "version": __version__,
                "informationUri": TOOL_URI,
                "rules": rules,
            }},
            "results": results,
            "properties": {
                "verdict": report["verdict"],
                "summary": report["summary"],
                "report_sha256": report["report_sha256"],
                "note": _LIMITS,
            },
        }],
    }
