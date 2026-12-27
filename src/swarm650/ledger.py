import hashlib, json
from pathlib import Path

GENESIS = "0" * 64

def _hash(prev: str, entry: dict) -> str:
    payload = prev + json.dumps(entry, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()

class Ledger:
    """Append-only, hash-chained, public transparency ledger (JSONL)."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.prev = GENESIS
        self.seq = 0
        if self.path.exists() and self.path.stat().st_size:
            lines = self.path.read_text().strip().splitlines()
            last = json.loads(lines[-1])
            self.prev, self.seq = last["hash"], last["seq"] + 1

    def append(self, event: str, data: dict) -> dict:
        entry = {"seq": self.seq, "event": event, "data": data, "prev": self.prev}
        entry["hash"] = _hash(self.prev, {k: entry[k] for k in ("seq","event","data","prev")})
        with self.path.open("a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        self.prev, self.seq = entry["hash"], self.seq + 1
        return entry

def verify(path) -> tuple[bool, int]:
    prev, count = GENESIS, 0
    for line in Path(path).read_text().strip().splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        if e["prev"] != prev or e["seq"] != count:
            return False, count
        if e["hash"] != _hash(prev, {k: e[k] for k in ("seq","event","data","prev")}):
            return False, count
        prev, count = e["hash"], count + 1
    return True, count


def head_hash(path) -> str:
    """Hash of the last entry, or GENESIS for an empty ledger."""
    lines = [line for line in Path(path).read_text().splitlines()
             if line.strip()]
    if not lines:
        return GENESIS
    return json.loads(lines[-1])["hash"]


def verify_anchored(path, expect_head=None, expect_entries=None) -> dict:
    """Verify the chain *and* compare it against a published anchor.

    Added in v1.1, because a hash chain alone proves internal
    consistency, not completeness: truncating the tail, or rewriting
    every entry and recomputing every hash from genesis, both produce
    a chain that ``verify`` accepts. Those attacks are only visible
    against a head hash / entry count published somewhere the attacker
    cannot also rewrite — the ``release`` event anchor in
    ``transparency/release-manifest.json``, a dashboard, a commit, or
    any copy a reader saved. This checks exactly that comparison;
    ``expect_head`` / ``expect_entries`` are the anchor values.
    """
    ok, count = verify(path)
    head = head_hash(path) if ok else None
    errors = []
    if not ok:
        errors.append(f"hash chain broken at entry {count}")
    if expect_entries is not None and count != expect_entries:
        errors.append(f"entry count {count} != anchored "
                      f"{expect_entries} (truncated or extended?)")
    if expect_head is not None and head != expect_head:
        errors.append(f"head hash {head} != anchored {expect_head} "
                      f"(history rewritten or truncated?)")
    return {"valid": ok and not errors, "entries": count,
            "head": head,
            "anchor": {"expect_head": expect_head,
                       "expect_entries": expect_entries},
            "errors": errors}
