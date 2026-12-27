from dataclasses import dataclass, asdict
import hashlib

ROLES = ("planner","researcher","builder","reviewer","tester",
         "documenter","auditor","security","data","operator")

@dataclass(frozen=True)
class Agent:
    id: str
    squad: int
    role: str
    reputation: int  # 0..100, deterministic starting score

    def to_dict(self):
        return asdict(self)

def generate_roster(count: int = 10000, seed: str = "captain650") -> list[Agent]:
    """Deterministically generate `count` agents in squads of 100."""
    if count <= 0:
        raise ValueError("count must be positive")
    roster = []
    for i in range(count):
        digest = hashlib.sha256(f"{seed}:{i}".encode()).digest()
        roster.append(Agent(
            id=f"A{i+1:05d}",
            squad=i // 100,
            role=ROLES[i % len(ROLES)],
            reputation=50 + digest[0] % 51,
        ))
    return roster
