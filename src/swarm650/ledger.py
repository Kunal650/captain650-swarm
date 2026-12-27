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
