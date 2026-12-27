from .agents import generate_roster, ROLES
from .ledger import Ledger

TASK_PLAN = [
    ("planner", "Break the goal into measurable milestones"),
    ("researcher", "Survey prior art and evidence"),
    ("builder", "Build the smallest working version"),
    ("tester", "Write and run verification tests"),
    ("security", "Threat-model the design and check for secrets"),
    ("auditor", "Audit the ledger and decisions"),
    ("documenter", "Document everything for the public"),
    ("reviewer", "Independent review and vote"),
]

class Captain650:
    """The boss: assigns work, never lets builders approve their own work."""
    def __init__(self, agent_count: int = 10000, ledger_path="transparency/ledger.jsonl"):
        self.roster = generate_roster(agent_count)
        self.ledger = Ledger(ledger_path)

    def _pick(self, role: str, used: set):
        candidates = [a for a in self.roster if a.role == role and a.id not in used]
        return max(candidates, key=lambda a: a.reputation)

    def run_goal(self, goal: str) -> dict:
        self.ledger.append("goal_received", {
            "goal": goal, "boss": "Captain650",
            "registered_agents": len(self.roster),
            "note": "Lightweight registered agents; model workers are batched and capped.",
        })
        used, assignments = set(), []
        for role, title in TASK_PLAN:
            agent = self._pick(role, used); used.add(agent.id)
            task = {"title": title, "role": role, "agent": agent.id, "squad": agent.squad}
            assignments.append(task)
            self.ledger.append("task_assigned", task)
        # Reviewers (not the builders) vote; Captain650 records the decision.
        voters = [a for a in self.roster if a.role in ("reviewer", "auditor")][:101]
        approvals = sum(1 for a in voters if a.reputation >= 60)
        decision = {"voters": len(voters), "approvals": approvals,
                    "accepted": approvals > len(voters) // 2, "decided_by": "Captain650"}
        self.ledger.append("decision", decision)
        return {"goal": goal, "agents": len(self.roster),
                "assignments": assignments, **decision}
