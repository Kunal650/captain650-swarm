"""Target audit: the Free Transparency Scan on any local checkout (v1.7).

``audit --target DIR`` runs the scan methodology on a client (or any)
agent-project directory. Honest scope:

- Read-only, offline, deterministic. No target code is executed, no
  network call is made, symlinks are never followed (so nothing
  outside the target can be read through one), and file reads are
  size-capped. ``.git``, ``node_modules`` and virtualenvs are skipped.
- Checks are evidence-based file-presence and content-pattern
  observations only. A mention of "budget" proves the word exists in
  scanned text, not that a cap is enforced; findings are phrased as
  observations, never judgments the scan cannot support.
- Secret-shaped strings are reported as ``file:line`` plus pattern
  kind. The matched value is never copied into the report.
- A finding is ``pass``, ``fail`` or ``known-gap`` (same vocabulary
  as the sample self-audit). ``fail`` is reserved for evidence of
  danger: secret-shaped strings or a committed ``.env`` file.
  Missing documentation/tests/CI are known gaps, not failures.
- Deterministic for a given tree: sorted traversal, relative paths,
  no timestamps or machine fields, caps noted when hit.
  ``report_sha256`` works exactly as in the sample audit.
- This is an advisory scan, not a security certification and not a
  pentest. Absence of a finding means "not observed in scanned
  text", never "proven safe".
"""
import os
import re
from collections import Counter
from pathlib import Path

from . import __version__
from .audit import AUDIT_FORMAT, SEVERITIES, _finding, report_hash

MAX_FILES = 5000
MAX_FILE_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_LOCATIONS = 50
MAX_LISTED = 10
LARGE_BINARY_BYTES = 1024 * 1024

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__",
             ".tox", ".mypy_cache", ".pytest_cache"}
BINARY_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico",
               ".pdf", ".zip", ".gz", ".tar", ".whl", ".so", ".dll",
               ".dylib", ".exe", ".bin", ".mp3", ".mp4", ".woff",
               ".woff2", ".ttf", ".otf", ".pyc", ".class", ".jar"}

# (kind, regex). The matched value is never reported.
_SECRET_PATTERNS = [
    ("aws-access-key-id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(
        r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"
        r"|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("openai-style-key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("private-key-block", re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("generic-credential-assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|password|passwd|access[_-]?token"
        r"|auth[_-]?token)\b\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']")),
]
_PLACEHOLDER = re.compile(
    r"(?i)^(your[-_]|example|placeholder|changeme|xxx+|<|\$\{|os\.environ"
    r"|process\.env|none|null|true|false|test|dummy|sample|redacted)")

_MENTIONS = {
    "prompts": re.compile(
        r"(?i)system[ _-]?prompt|prompt[ _-]?template|SYSTEM_PROMPT"),
    "tools": re.compile(
        r"(?i)tool[ _-]?definition|function[ _-]?calling|tools\s*=\s*\["
        r"|\"tools\"\s*:|@tool\b|def\s+\w*tool\w*\s*\("),
    "budget": re.compile(
        r"(?i)budget|rate[ _-]?limit|max[ _-]?tokens|cost[ _-]?cap"
        r"|spending[ _-]?limit|quota"),
    "approval": re.compile(
        r"(?i)human[ _-]?in[ _-]?the[ _-]?loop|approval|approve"
        r"|manual[ _-]?review|confirm[ _-]?before"),
}
_TODO = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")

_DEP_MANIFESTS = {
    "pyproject.toml", "requirements.txt", "setup.py", "Pipfile",
    "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "Cargo.toml", "go.mod", "Gemfile", "composer.json", "pom.xml",
    "build.gradle", "build.gradle.kts",
}
_CI_PATHS = (".github/workflows", ".gitlab-ci.yml", ".circleci",
             "azure-pipelines.yml", "Jenkinsfile", ".travis.yml")
_LOG_HINTS = ("ledger", "audit-log", "audit_log", "transparency",
              "activity-log", "decision-log")


def _is_binary(path, head):
    return path.suffix.lower() in BINARY_EXTS or b"\x00" in head


def _scan(root):
    """Walk root deterministically; return scan state dict."""
    root = Path(root)
    state = {
        "files": [],            # relative posix paths, sorted
        "sizes": {},
        "secret_hits": [],      # {file, line, kind} — never the value
        "todo_count": 0,
        "text_lines": 0,
        "mentions": {k: [] for k in _MENTIONS},
        "large_binaries": [],
        "env_files": [],
        "skipped_symlinks": [],
        "skipped_dirs": [],
        "truncated_files": 0,
        "file_cap_hit": False,
        "total_cap_hit": False,
        "bytes_read": 0,
    }
    total = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        kept = []
        for name in dirnames:
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            if full.is_symlink():
                state["skipped_symlinks"].append(rel)
            elif name in SKIP_DIRS:
                state["skipped_dirs"].append(rel)
            else:
                kept.append(name)
        dirnames[:] = kept
        for name in sorted(filenames):
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            if full.is_symlink():
                state["skipped_symlinks"].append(rel)
                continue
            if len(state["files"]) >= MAX_FILES:
                state["file_cap_hit"] = True
                continue
            try:
                size = full.stat().st_size
            except OSError:
                continue
            state["files"].append(rel)
            state["sizes"][rel] = size
            base = name.lower()
            if base == ".env" or (base.startswith(".env.")
                                  and not base.endswith(
                                      (".example", ".sample",
                                       ".template", ".dist"))):
                state["env_files"].append(rel)
            if total >= MAX_TOTAL_BYTES:
                state["total_cap_hit"] = True
                continue
            try:
                with full.open("rb") as fh:
                    data = fh.read(MAX_FILE_BYTES + 1)
            except OSError:
                continue
            if len(data) > MAX_FILE_BYTES:
                state["truncated_files"] += 1
                data = data[:MAX_FILE_BYTES]
            total += len(data)
            state["bytes_read"] = total
            if _is_binary(full, data[:8192]):
                if size > LARGE_BINARY_BYTES:
                    state["large_binaries"].append(
                        {"file": rel, "bytes": size})
                continue
            text = data.decode("utf-8", errors="ignore")
            lines = text.splitlines()
            state["text_lines"] += len(lines)
            state["todo_count"] += len(_TODO.findall(text))
            for key, pattern in _MENTIONS.items():
                if pattern.search(text) or (
                        key == "prompts" and re.search(
                            r"(?i)prompt|system", name)):
                    if len(state["mentions"][key]) < MAX_LISTED:
                        state["mentions"][key].append(rel)
            for lineno, line in enumerate(lines, 1):
                for kind, pattern in _SECRET_PATTERNS:
                    match = pattern.search(line)
                    if not match:
                        continue
                    if kind == "generic-credential-assignment" and \
                            _PLACEHOLDER.match(match.group(1)):
                        continue
                    if re.search(r"(?i)example|fake|dummy|xxxx|1234567890|abcdef",
                                 match.group(0)):
                        continue  # obvious fixture/placeholder
                    if kind == "private-key-block":
                        nxt = (lines[lineno].strip()
                               if lineno < len(lines) else "")
                        if not re.fullmatch(r"[A-Za-z0-9+/=]{20,}",
                                            nxt):
                            continue  # header mentioned, no body
                    if len(state["secret_hits"]) < MAX_LOCATIONS:
                        state["secret_hits"].append(
                            {"file": rel, "line": lineno,
                             "kind": kind})
                    break
    state["files"].sort()
    state["secret_hits"].sort(
        key=lambda h: (h["file"], h["line"], h["kind"]))
    state["large_binaries"].sort(key=lambda b: b["file"])
    state["env_files"].sort()
    state["skipped_symlinks"].sort()
    state["skipped_dirs"].sort()
    for key in state["mentions"]:
        state["mentions"][key] = sorted(set(state["mentions"][key]))
    return state


def _present(files, *names):
    lowered = {f.lower(): f for f in files}
    for name in names:
        if name.lower() in lowered:
            return lowered[name.lower()]
    return None


def _mention_finding(fid, title, files, evidence, present_text,
                     absent_text):
    if files:
        return _finding(fid, title, "pass", "info",
                        {"mention_files": files,
                         "note": present_text},
                        evidence,
                        "None from this scan. A mention is evidence "
                        "the topic is written down, not proof it is "
                        "enforced; the paid audit checks behaviour.")
    return _finding(fid, title, "known-gap", "low",
                    {"mention_files": [], "note": absent_text},
                    evidence,
                    "If this exists outside the scanned text, say "
                    "where. If not, write it down where the code "
                    "lives — undocumented controls cannot be "
                    "audited.")


def run_target_audit(target):
    """Audit any local directory read-only; return the report dict.

    Raises ValueError if target is not an existing directory.
    """
    root = Path(target)
    if not root.is_dir():
        raise ValueError(f"target is not a directory: {target}")
    root = root.resolve()
    s = _scan(root)
    files = s["files"]
    evidence = "python3 -m swarm650 audit --target <dir>"
    findings = []

    docs = {
        "readme": _present(files, "README.md", "README.rst",
                           "README.txt", "README"),
        "license": _present(files, "LICENSE", "LICENSE.md",
                            "LICENSE.txt", "LICENCE", "COPYING"),
        "security_policy": _present(files, "SECURITY.md",
                                    ".github/SECURITY.md",
                                    "docs/SECURITY.md"),
        "contributing": _present(files, "CONTRIBUTING.md",
                                 ".github/CONTRIBUTING.md",
                                 "docs/CONTRIBUTING.md"),
    }
    missing = sorted(k for k, v in docs.items() if not v)
    findings.append(_finding(
        "target-docs",
        "README, license, security policy and contributing guide",
        "pass" if not missing else "known-gap",
        "info" if not missing else "medium",
        {"present": {k: v for k, v in sorted(docs.items())},
         "missing": missing},
        evidence,
        "None if all present. Each missing file is a question a "
        "user, auditor or contributor cannot answer from the repo."))

    ci = [f for f in files
          if any(f == p or f.startswith(p + "/") for p in _CI_PATHS)]
    findings.append(_finding(
        "target-ci", "CI workflow present",
        "pass" if ci else "known-gap",
        "info" if ci else "medium",
        {"ci_files": ci[:MAX_LISTED],
         "note": "Presence only; this offline scan cannot see "
                 "whether CI runs or passes."},
        evidence,
        "None if present. Without CI, 'tests pass' is a claim, "
        "not a public fact."))

    tests = [f for f in files
             if f.startswith(("tests/", "test/", "spec/"))
             or re.search(r"(^|/)(test_[^/]+|[^/]+_test|[^/]+\.test"
                          r"|[^/]+\.spec)\.[a-z]+$", f)]
    findings.append(_finding(
        "target-tests", "Tests present",
        "pass" if tests else "known-gap",
        "info" if tests else "medium",
        {"test_files": tests[:MAX_LISTED],
         "test_file_count": len(tests),
         "note": "Presence only; target code is never executed."},
        evidence,
        "None if present. Agent behaviour without tests cannot "
        "be regression-checked by anyone."))

    hits = s["secret_hits"]
    findings.append(_finding(
        "target-secrets", "No secret-shaped strings in scanned text",
        "fail" if hits else "pass",
        "high" if hits else "info",
        {"hits": hits, "hit_count_capped_at": MAX_LOCATIONS,
         "note": "Locations and pattern kinds only; matched values "
                 "are never copied into this report. A hit may be "
                 "a fixture or a revoked key — only the owner can "
                 "say, and rotating is cheaper than wondering."},
        evidence,
        "Rotate anything real, purge it from history, and move "
        "secrets to environment/secret storage. Never paste the "
        "value into an issue or report."))

    findings.append(_finding(
        "target-env-files", "No committed .env file",
        "fail" if s["env_files"] else "pass",
        "high" if s["env_files"] else "info",
        {"env_files": s["env_files"],
         "note": ".env.example/.sample/.template are not flagged."},
        evidence,
        "Remove it from the repo and history, rotate anything it "
        "held, ship a .env.example with placeholder names only."))

    logs = [f for f in files
            if any(h in f.lower() for h in _LOG_HINTS)
            or f.lower() in ("changelog.md", "history.md")]
    findings.append(_finding(
        "target-transparency-log",
        "Transparency / audit log or changelog present",
        "pass" if logs else "known-gap",
        "info" if logs else "low",
        {"log_files": logs[:MAX_LISTED]},
        evidence,
        "None if present. Decisions nobody recorded cannot be "
        "audited after the fact."))

    manifests = sorted({Path(f).name for f in files
                        if Path(f).name in _DEP_MANIFESTS})
    findings.append(_finding(
        "target-dependency-manifest", "Dependency manifest present",
        "pass" if manifests else "known-gap",
        "info" if manifests else "low",
        {"manifests": manifests,
         "note": "A project with zero dependencies may honestly "
                 "have only a project file; absence is a question, "
                 "not an accusation."},
        evidence,
        "None if present. Undeclared dependencies are un-auditable "
        "supply chain."))

    per_k = (round(1000 * s["todo_count"] / s["text_lines"], 2)
             if s["text_lines"] else 0.0)
    dense = per_k > 20
    findings.append(_finding(
        "target-todo-density", "TODO/FIXME density",
        "known-gap" if dense else "pass",
        "low" if dense else "info",
        {"todo_fixme_count": s["todo_count"],
         "text_lines_scanned": s["text_lines"],
         "per_1000_lines": per_k},
        evidence,
        "None at low density. High density usually means known "
        "unfinished work is scattered instead of tracked."))

    findings.append(_finding(
        "target-large-binaries", "No large binary files",
        "known-gap" if s["large_binaries"] else "pass",
        "medium" if s["large_binaries"] else "info",
        {"large_binaries": s["large_binaries"][:MAX_LISTED],
         "threshold_bytes": LARGE_BINARY_BYTES},
        evidence,
        "None if absent. Large binaries bloat clones and hide "
        "content from review; use releases or Git LFS."))

    findings.append(_mention_finding(
        "target-agent-prompts", "Prompt / system-prompt material",
        s["mentions"]["prompts"], evidence,
        "Prompt material found in scanned text; whether it is "
        "versioned, reviewed or injected safely is beyond a "
        "pattern scan.",
        "No prompt/system-prompt mention found in scanned text. "
        "Prompts may live in a database or config service."))
    findings.append(_mention_finding(
        "target-agent-tools", "Tool / function definitions",
        s["mentions"]["tools"], evidence,
        "Tool/function-definition patterns found; permissions and "
        "side effects per tool are beyond a pattern scan.",
        "No tool/function-definition pattern found in scanned "
        "text."))
    findings.append(_mention_finding(
        "target-budget-limits", "Budget / rate-limit mentions",
        s["mentions"]["budget"], evidence,
        "Budget/rate-limit vocabulary found; a mention is not a "
        "hard cap.",
        "No budget/rate-limit mention found in scanned text. An "
        "agent without a written cap can spend until something "
        "else stops it."))
    findings.append(_mention_finding(
        "target-human-approval", "Human-approval mentions",
        s["mentions"]["approval"], evidence,
        "Human-approval vocabulary found; which actions actually "
        "wait for a human is beyond a pattern scan.",
        "No human-approval mention found in scanned text. Which "
        "actions can the agent take unreviewed?"))

    truncated = s["file_cap_hit"] or s["total_cap_hit"] \
        or s["truncated_files"] > 0
    findings.append(_finding(
        "target-scan-coverage", "Scan coverage and caps",
        "known-gap" if truncated else "pass",
        "low" if truncated else "info",
        {"files_seen": len(files),
         "bytes_read": s["bytes_read"],
         "skipped_dirs": s["skipped_dirs"],
         "skipped_symlinks": s["skipped_symlinks"],
         "files_truncated_at_bytes": MAX_FILE_BYTES,
         "truncated_file_count": s["truncated_files"],
         "file_cap": MAX_FILES, "file_cap_hit": s["file_cap_hit"],
         "total_bytes_cap": MAX_TOTAL_BYTES,
         "total_cap_hit": s["total_cap_hit"],
         "note": "Symlinks are never followed, so nothing outside "
                 "the target is read. Skipped/truncated material "
                 "was not audited."},
        evidence,
        "None if nothing was truncated. If caps were hit, treat "
        "absence of findings in unscanned material as unknown."))

    by_status = Counter(f["status"] for f in findings)
    by_severity = Counter(f["severity"] for f in findings
                          if f["status"] != "pass")
    verdict = ("fail" if by_status.get("fail")
               else "pass-with-known-gaps"
               if by_status.get("known-gap") else "pass")
    report = {
        "format": AUDIT_FORMAT,
        "version": __version__,
        "subject": {
            "name": root.name,
            "kind": "target audit (free transparency scan)",
            "note": "Read-only offline pattern scan of a local "
                    "directory. No target code executed, no network "
                    "call, symlinks never followed, secret values "
                    "never copied into the report. Advisory only; "
                    "not a security certification."},
        "methodology": {
            "offers": ["free-scan"],
            "checks": [f["id"] for f in findings],
            "network_calls": 0,
            "writes_to_public_state": False,
            "executes_target_code": False,
            "note": "File-presence and content-pattern observations "
                    "only. Mentions prove vocabulary exists in "
                    "scanned text, not that controls are enforced."},
        "findings": findings,
        "summary": {
            "total": len(findings),
            "pass": by_status.get("pass", 0),
            "fail": by_status.get("fail", 0),
            "known_gaps": by_status.get("known-gap", 0),
            "open_by_severity": {sev: by_severity.get(sev, 0)
                                 for sev in SEVERITIES
                                 if sev != "info"}},
        "verdict": verdict,
        "note": "Deterministic for a given tree (relative paths, "
                "no timestamps). report_sha256 is the SHA-256 of "
                "this report's canonical JSON with the hash field "
                "excluded.",
    }
    report["report_sha256"] = report_hash(report)
    return report


def render_target_audit_markdown(report) -> str:
    """Deterministic Markdown rendering of a target-audit report."""
    import json
    subject = report["subject"]
    summary = report["summary"]
    lines = [
        f"# Free Transparency Scan — {subject['name']}",
        "",
        "> Read-only offline pattern scan of a local directory. No",
        "> target code was executed, no network call was made,",
        "> symlinks were never followed, and secret values are",
        "> never copied into this report (locations and pattern",
        "> kinds only). Advisory only — not a security",
        "> certification. Mentions prove vocabulary exists in",
        "> scanned text, not that controls are enforced.",
        "",
        f"- Subject: {subject['name']} "
        f"({subject['kind']})",
        f"- Report format: `{report['format']}` · "
        f"version {report['version']}",
        f"- Verdict: **{report['verdict']}** — {summary['pass']} "
        f"pass, {summary['fail']} fail, {summary['known_gaps']} "
        f"known gaps of {summary['total']} findings",
        f"- Report SHA-256: `{report['report_sha256']}` "
        "(canonical JSON, hash field excluded)",
        "",
        "## Findings",
        "",
        "| # | Finding | Status | Severity |",
        "|---|---|---|---|",
    ]
    for i, finding in enumerate(report["findings"], 1):
        lines.append(f"| {i} | {finding['title']} "
                     f"(`{finding['id']}`) | {finding['status']} "
                     f"| {finding['severity']} |")
    lines += ["", "## Evidence and recommendations", ""]
    for i, finding in enumerate(report["findings"], 1):
        lines += [
            f"### {i}. {finding['title']}",
            "",
            f"- Status: **{finding['status']}** · severity "
            f"{finding['severity']}",
            f"- Evidence: `{finding['evidence_command']}`",
            "- Observed: `" + json.dumps(finding["observed"],
                                         sort_keys=True) + "`",
            f"- Recommendation: {finding['recommendation']}",
            "",
        ]
    lines += [
        "## What this scan does and does not prove",
        "",
        "It proves what was present or absent in the scanned text",
        "at scan time, within the stated caps. It does not prove",
        "the agent is safe, that mentioned controls are enforced,",
        "or that unscanned material (skipped dirs, symlinks,",
        "truncated files, hosted config) is clean. A paid Agent",
        "Audit Starter goes further against material the client",
        "chooses to share — never their credentials.",
        "",
    ]
    return "\n".join(lines)
