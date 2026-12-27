import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650 import cli
from swarm650.ledger import Ledger, verify as verify_ledger
from swarm650.release import (build_manifest, canonical_bytes,
                              verify_release, write_release)


def make_root(d):
    root = Path(d)
    (root / "src").mkdir()
    (root / "tests").mkdir()
    (root / "transparency").mkdir()
    (root / "README.md").write_text("# demo\n")
    (root / "src" / "mod.py").write_text("X = 1\n")
    (root / "tests" / "test_demo.py").write_text(
        "import unittest\n"
        "class T(unittest.TestCase):\n"
        "    def test_one(self): pass\n"
        "    def test_two(self): pass\n")
    Ledger(root / "transparency" / "ledger.jsonl").append(
        "goal_received", {"goal": "demo"})
    return root


class TestRelease(unittest.TestCase):
    def test_manifest_is_deterministic_and_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            first = write_release(root, version="9.9.9")
            manifest_bytes_1 = (root / "transparency"
                                / "release-manifest.json").read_bytes()
            second = write_release(root, version="9.9.9")
            manifest_bytes_2 = (root / "transparency"
                                / "release-manifest.json").read_bytes()
            # Generating twice yields identical bytes, and the second
            # run does not append a duplicate release event.
            self.assertEqual(manifest_bytes_1, manifest_bytes_2)
            self.assertEqual(first["manifest_sha256"],
                             second["manifest_sha256"])
            self.assertTrue(second["already_recorded"])
            self.assertEqual(first["release_event_seq"],
                             second["release_event_seq"])
            # Canonical form: recomputing from the parsed manifest
            # reproduces the file byte-for-byte.
            parsed = json.loads(manifest_bytes_1)
            self.assertEqual(canonical_bytes(parsed), manifest_bytes_1)
            self.assertEqual(parsed["version"], "9.9.9")
            self.assertEqual(parsed["test_count"], 2)
            self.assertEqual(parsed["ledger"]["entries"], 1)
            # Every shipped file is hashed; manifest and ledger are not.
            self.assertEqual(set(parsed["files"]),
                             {"README.md", "src/mod.py",
                              "tests/test_demo.py"})
            self.assertEqual(
                parsed["files"]["README.md"],
                hashlib.sha256(b"# demo\n").hexdigest())

    def test_release_event_anchors_manifest_in_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            result = write_release(root, version="9.9.9")
            ok, errors = verify_release(root)
            self.assertTrue(ok, errors)
            chain_ok, count = verify_ledger(
                root / "transparency" / "ledger.jsonl")
            self.assertTrue(chain_ok)
            self.assertEqual(count, 2)  # goal + release
            lines = (root / "transparency" / "ledger.jsonl") \
                .read_text().strip().splitlines()
            event = json.loads(lines[-1])
            self.assertEqual(event["event"], "release")
            self.assertEqual(event["data"]["manifest_sha256"],
                             result["manifest_sha256"])
            self.assertEqual(event["data"]["signature_type"],
                             "ledger-hash-chain")

    def test_verify_detects_tampered_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            write_release(root, version="9.9.9")
            (root / "src" / "mod.py").write_text("X = 2  # tampered\n")
            ok, errors = verify_release(root)
            self.assertFalse(ok)
            self.assertTrue(any("src/mod.py" in e for e in errors), errors)

    def test_verify_detects_missing_and_extra_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            write_release(root, version="9.9.9")
            (root / "README.md").unlink()
            (root / "sneaky.py").write_text("pass\n")
            ok, errors = verify_release(root)
            self.assertFalse(ok)
            self.assertTrue(any("missing" in e and "README.md" in e
                                for e in errors), errors)
            self.assertTrue(any("not in manifest" in e and "sneaky.py" in e
                                for e in errors), errors)

    def test_verify_detects_tampered_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            write_release(root, version="9.9.9")
            path = root / "transparency" / "release-manifest.json"
            manifest = json.loads(path.read_bytes())
            manifest["test_count"] = 999
            path.write_bytes(canonical_bytes(manifest))
            ok, errors = verify_release(root)
            self.assertFalse(ok)
            self.assertTrue(any("no ledger" in e for e in errors), errors)

    def test_cli_release_and_verify_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            out = io.StringIO()
            with redirect_stdout(out):
                code = cli.main(["release", "--root", str(root)])
            self.assertEqual(code, 0)
            self.assertIn("manifest_sha256", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = cli.main(["release", "--root", str(root), "--verify"])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out.getvalue())["valid"])

            (root / "README.md").write_text("# changed\n")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = cli.main(["release", "--root", str(root), "--verify"])
            self.assertEqual(code, 1)  # fails loudly
            self.assertFalse(json.loads(out.getvalue())["valid"])
            self.assertIn("README.md", err.getvalue())

    def test_build_manifest_includes_ci_excludes_caches(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(d)
            ci = root / ".github" / "workflows"
            ci.mkdir(parents=True)
            (ci / "ci.yml").write_text("name: CI\n")
            cache = root / "src" / "__pycache__"
            cache.mkdir()
            (cache / "mod.cpython-312.pyc").write_bytes(b"\x00")
            manifest = build_manifest(root, version="9.9.9")
            # Since v1.6.0 the workflow is published on GitHub, so
            # it is hashed like any other shipped file.
            self.assertIn(".github/workflows/ci.yml", manifest["files"])
            self.assertFalse(any("__pycache__" in p
                                 for p in manifest["files"]))


if __name__ == "__main__":
    unittest.main()
