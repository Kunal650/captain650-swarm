"""Signed releases and reproducible builds (v0.4).

Honest scope — read this before trusting the word "signed":

This module does NOT use a cryptographic identity key, and it does not
pretend to. There is no private key, no certificate, and no claim about
*who* produced a release. What it provides is tamper evidence:

1. A release manifest lists the SHA-256 of every shipped file, the
   version, the transparency-ledger head hash and entry count at release
   time, and the test count. The manifest is canonical JSON (sorted keys,
   fixed separators), so anyone can recompute it byte-for-byte.
2. The SHA-256 of those exact manifest bytes is appended to the public
   hash-chained transparency ledger as a ``release`` event. Changing any
   shipped file afterwards, or rewriting the manifest, breaks either the
   file hashes or the ledger chain — loudly, in ``verify_release``.

That is a hash-chain anchor, not an identity signature. A real signing
key plugs in later without changing the manifest format: sign the same
``manifest_sha256`` value (e.g. with an Ed25519 key whose public half is
published in the repo), store the signature next to the manifest, and
verify it in ``verify_release`` in addition to the ledger anchor. Until
then, trust comes from the public ledger history, not from a key.

Excluded from the file hashes, deliberately:
- the manifest itself (a file cannot contain its own hash; its hash
  lives in the ledger release event instead),
- the ledger file (covered separately by its head hash + entry count,
  and it grows by the release event itself),
- ``.github/workflows/ci.yml`` (not published yet: the GitHub App lacks
  workflows permission, so a checkout from GitHub would not have it).
  The ``.github`` issue/PR templates are NOT excluded: they publish
  fine, so they are hashed like any other shipped file and a GitHub
  checkout verifies against the same manifest,
- VCS/cache noise: ``.git/``, ``__pycache__/``, ``*.pyc``, ``.venv/``.
"""
import ast
import hashlib
import json
from pathlib import Path

from . import __version__
from .ledger import GENESIS, Ledger, verify as verify_ledger

MANIFEST_FORMAT = "captain650-swarm-release-manifest/1"
DEFAULT_MANIFEST = "transparency/release-manifest.json"
DEFAULT_LEDGER = "transparency/ledger.jsonl"
EXCLUDED_DIRS = {".git", "__pycache__", ".venv"}
EXCLUDED_FILES = {".github/workflows/ci.yml"}


def canonical_bytes(obj) -> bytes:
    """The one true serialization: sorted keys, fixed separators, LF end."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True)
    return (text + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def shipped_files(root, manifest_rel=DEFAULT_MANIFEST,
                  ledger_rel=DEFAULT_LEDGER):
    """Sorted repo-relative paths of every shipped file under root."""
    root = Path(root)
    excluded = {manifest_rel, ledger_rel} | EXCLUDED_FILES
    paths = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part in EXCLUDED_DIRS for part in Path(rel).parts):
            continue
        if rel in excluded or rel.endswith(".pyc"):
            continue
        if ".muse-github-snapshot-sync.json" in rel:
            continue
        paths.append(rel)
    return sorted(paths)


def count_tests(root) -> int:
    """Count test methods by parsing tests/test_*.py (no imports run)."""
    total = 0
    tests_dir = Path(root) / "tests"
    if not tests_dir.is_dir():
        return 0
    for p in sorted(tests_dir.glob("test_*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                total += sum(
                    1 for item in node.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and item.name.startswith("test"))
    return total


def _ledger_state(root, ledger_rel, version):
    """(head, entries) of the ledger as the manifest should record it.

    If the last entry is already the release event for this version, the
    manifest describes the ledger *before* that event. That makes
    regeneration idempotent: generating twice yields identical bytes
    instead of chasing its own tail.
    """
    path = Path(root) / ledger_rel
    if not path.exists() or not path.stat().st_size:
        return GENESIS, 0
    entries = [json.loads(line) for line in
               path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not entries:
        return GENESIS, 0
    last = entries[-1]
    if (last.get("event") == "release"
            and last.get("data", {}).get("version") == version):
        return last["prev"], last["seq"]
    return last["hash"], len(entries)


def build_manifest(root=".", version=None, manifest_rel=DEFAULT_MANIFEST,
                   ledger_rel=DEFAULT_LEDGER) -> dict:
    root = Path(root)
    version = version or __version__
    files = {rel: _sha256((root / rel).read_bytes())
             for rel in shipped_files(root, manifest_rel, ledger_rel)}
    head, entries = _ledger_state(root, ledger_rel, version)
    return {
        "format": MANIFEST_FORMAT,
        "version": version,
        "files": files,
        "file_count": len(files),
        "ledger": {"path": ledger_rel, "head": head, "entries": entries},
        "test_count": count_tests(root),
        "signature": {
            "type": "ledger-hash-chain",
            "algorithm": "sha256",
            "note": ("Tamper-evident anchor, not an identity signature: "
                     "sha256 of this manifest's canonical bytes is "
                     "recorded in a 'release' event in the public "
                     "hash-chained ledger. A real signing key would "
                     "sign that same hash; see src/swarm650/release.py."),
        },
    }


def write_release(root=".", version=None, manifest_rel=DEFAULT_MANIFEST,
                  ledger_rel=DEFAULT_LEDGER) -> dict:
    """Generate the manifest and anchor its hash in the ledger.

    Idempotent: if the identical release event is already the ledger's
    last entry, nothing is appended and the manifest bytes are unchanged.
    """
    root = Path(root)
    manifest = build_manifest(root, version, manifest_rel, ledger_rel)
    data = canonical_bytes(manifest)
    manifest_path = root / manifest_rel
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(data)
    digest = _sha256(data)

    ledger_path = root / ledger_rel
    last = None
    if ledger_path.exists() and ledger_path.stat().st_size:
        lines = [l for l in ledger_path.read_text(encoding="utf-8")
                 .splitlines() if l.strip()]
        if lines:
            last = json.loads(lines[-1])
    already = (last is not None and last.get("event") == "release"
               and last.get("data", {}).get("manifest_sha256") == digest
               and last.get("data", {}).get("version") == manifest["version"])
    event = last if already else Ledger(ledger_path).append("release", {
        "version": manifest["version"],
        "manifest_path": manifest_rel,
        "manifest_sha256": digest,
        "file_count": manifest["file_count"],
        "test_count": manifest["test_count"],
        "signed_by": "Captain650",
        "signature_type": "ledger-hash-chain",
    })
    return {"version": manifest["version"], "manifest": manifest_rel,
            "manifest_sha256": digest, "file_count": manifest["file_count"],
            "test_count": manifest["test_count"],
            "ledger_entries_before_release": manifest["ledger"]["entries"],
            "release_event_seq": event["seq"],
            "already_recorded": already}


def verify_release(root=".", manifest_rel=DEFAULT_MANIFEST,
                   ledger_rel=DEFAULT_LEDGER):
    """Return (ok, errors). Every mismatch is named; nothing is silent."""
    root = Path(root)
    errors = []
    manifest_path = root / manifest_rel
    if not manifest_path.exists():
        return False, [f"manifest missing: {manifest_rel}"]
    raw = manifest_path.read_bytes()
    try:
        manifest = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        return False, [f"manifest is not valid JSON: {exc}"]
    if raw != canonical_bytes(manifest):
        errors.append("manifest is not in canonical form "
                       "(regenerate with: python3 -m swarm650 release)")
    if manifest.get("format") != MANIFEST_FORMAT:
        errors.append(f"unknown manifest format: {manifest.get('format')!r}")

    recorded = manifest.get("files", {})
    current = {rel: _sha256((root / rel).read_bytes())
               for rel in shipped_files(root, manifest_rel, ledger_rel)}
    for rel in sorted(set(recorded) | set(current)):
        if rel not in current:
            errors.append(f"file missing: {rel}")
        elif rel not in recorded:
            errors.append(f"file not in manifest: {rel}")
        elif recorded[rel] != current[rel]:
            errors.append(f"file changed since release: {rel}")
    if manifest.get("file_count") != len(recorded):
        errors.append("file_count does not match the files table")
    if manifest.get("test_count") != count_tests(root):
        errors.append("test_count does not match tests/ "
                      f"({manifest.get('test_count')} recorded, "
                      f"{count_tests(root)} found)")

    ledger_path = root / ledger_rel
    if not ledger_path.exists():
        errors.append(f"ledger missing: {ledger_rel}")
        return False, errors
    chain_ok, _ = verify_ledger(ledger_path)
    if not chain_ok:
        errors.append("transparency ledger hash chain is broken")
    entries = [json.loads(line) for line in
               ledger_path.read_text(encoding="utf-8").splitlines()
               if line.strip()]
    digest = _sha256(raw)
    anchors = [e for e in entries if e.get("event") == "release"
               and e.get("data", {}).get("manifest_sha256") == digest
               and e.get("data", {}).get("version") == manifest.get("version")]
    if not anchors:
        errors.append("no ledger 'release' event anchors this manifest "
                      f"(sha256 {digest})")
    else:
        anchor = anchors[-1]
        led = manifest.get("ledger", {})
        if anchor["prev"] != led.get("head"):
            errors.append("manifest ledger head does not match the "
                          "release event's predecessor")
        if anchor["seq"] != led.get("entries"):
            errors.append("manifest ledger entry count does not match "
                          "the release event's position")
    return not errors, errors
