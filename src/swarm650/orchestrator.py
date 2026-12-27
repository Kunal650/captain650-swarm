from .agents import generate_roster, ROLES
from .ledger import Ledger
from .reputation import apply_reputation, load_entries
from .workers import Budget, MockWorker, TaskPacket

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
        # Earned reputation (v0.6): agents with worker outcomes in the
        # public ledger are scored from those outcomes, replayed
        # deterministically; everyone else keeps the seeded score.
        # Picks and reviewer/auditor approvals use effective scores.
        self.roster = apply_reputation(
            generate_roster(agent_count), load_entries(ledger_path))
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
        decision = self._vote(exclude=used)
        self.ledger.append("decision", decision)
        return {"goal": goal, "agents": len(self.roster),
                "assignments": assignments, **decision}

    def _vote(self, exclude: set) -> dict:
        """Reviewers/auditors who did no work on this goal vote.

        Builders (and every other worker on the goal) cannot approve their
        own work; Captain650 records the outcome.
        """
        voters = [a for a in self.roster
                  if a.role in ("reviewer", "auditor") and a.id not in exclude][:101]
        approvals = sum(1 for a in voters if a.reputation >= 60)
        return {"voters": len(voters), "approvals": approvals,
                "voter_ids": [a.id for a in voters],
                "accepted": approvals > len(voters) // 2,
                "decided_by": "Captain650"}

    def run_goal_with_workers(self, goal: str, budget_credits: int = 100,
                              worker=None, constraints=(),
                              deadline: str = "") -> dict:
        """Run a goal through worker adapters under a hard budget cap (v0.3).

        The budget and worker are logged before any task runs. Each task
        packet and result packet is hashed into the ledger. If a task's
        estimated (or actual) cost would exceed the remaining budget, the
        run stops, logs ``budget_exceeded``, and spends nothing further.
        Acceptance still requires a reviewer/auditor vote with the workers
        excluded, plus every task completed within budget.
        """
        worker = worker or MockWorker()
        budget = Budget(budget_credits)
        self.ledger.append("worker_run_started", {
            "goal": goal, "boss": "Captain650", "worker": worker.name,
            "registered_agents": len(self.roster),
            "planned_tasks": len(TASK_PLAN),
            "budget": budget.to_dict(),
            "constraints": list(constraints), "deadline": deadline,
        })
        used, results, stopped_reason = set(), [], None
        for index, (role, title) in enumerate(TASK_PLAN, start=1):
            agent = self._pick(role, used); used.add(agent.id)
            task = TaskPacket(
                task_id=f"T{index:02d}", goal=goal, title=title, role=role,
                agent_id=agent.id, constraints=tuple(constraints),
                budget_credits=budget.remaining_credits, deadline=deadline)
            try:
                estimate = worker.estimate_cost(task)
            except Exception as exc:  # worker failed before spending
                stopped_reason = "worker_error"
                self.ledger.append("worker_error", {
                    "task_id": task.task_id, "role": role,
                    "agent": agent.id, "worker": worker.name,
                    "error": f"{type(exc).__name__}: {exc}",
                    "budget": budget.to_dict(),
                    "note": "Estimate failed; task not started, "
                            "nothing was spent on it.",
                })
                break
            if not budget.can_afford(estimate):
                stopped_reason = "budget_exceeded"
                self.ledger.append("budget_exceeded", {
                    "task_id": task.task_id, "role": role, "agent": agent.id,
                    "worker": worker.name, "estimated_cost_credits": estimate,
                    "budget": budget.to_dict(),
                    "note": "Task not started; nothing was spent on it.",
                })
                break
            self.ledger.append("task_packet", {
                "packet_hash": task.hash, "packet": task.to_dict(),
                "estimated_cost_credits": estimate,
            })
            try:
                result = worker.run(task)
            except Exception as exc:  # graceful worker failure (v0.6)
                stopped_reason = "worker_error"
                self.ledger.append("worker_error", {
                    "task_id": task.task_id, "role": role,
                    "agent": agent.id, "worker": worker.name,
                    "error": f"{type(exc).__name__}: {exc}",
                    "budget": budget.to_dict(),
                    "note": "Worker failed; run stopped, "
                            "nothing was charged for this task.",
                })
                break
            if (result.task_id != task.task_id
                    or result.agent_id != task.agent_id
                    or not budget.can_afford(result.cost_credits)):
                stopped_reason = "budget_exceeded"
                self.ledger.append("budget_exceeded", {
                    "task_id": task.task_id, "role": role, "agent": agent.id,
                    "worker": worker.name,
                    "result_packet_hash": result.hash,
                    "actual_cost_credits": result.cost_credits,
                    "budget": budget.to_dict(),
                    "note": "Result rejected: mismatched packet or cost "
                            "over the hard cap. Not charged, not accepted.",
                })
                break
            budget.charge(result.cost_credits)
            results.append(result)
            self.ledger.append("result_packet", {
                "packet_hash": result.hash, "packet": result.to_dict(),
                "budget": budget.to_dict(),
            })
        completed = len(results) == len(TASK_PLAN)
        decision = self._vote(exclude=used)
        decision.update({
            "accepted": bool(completed and decision["accepted"]),
            "completed_tasks": len(results), "planned_tasks": len(TASK_PLAN),
            "worker": worker.name, "budget": budget.to_dict(),
            "stopped_reason": stopped_reason,
        })
        self.ledger.append("decision", decision)
        return {"goal": goal, "agents": len(self.roster),
                "worker": worker.name,
                "results": [r.to_dict() for r in results], **decision}
