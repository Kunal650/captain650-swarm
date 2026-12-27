"""Model-backed worker adapters with hard budget caps (v0.3).

A worker receives a :class:`TaskPacket` and returns a :class:`ResultPacket`.
Both packets are hashed into the public transparency ledger by the
orchestrator, so anyone can audit what was asked, what came back, and what
it cost.

Rules that keep this safe and open:

- Zero dependencies and no API keys required: :class:`MockWorker` is a
  deterministic dry-run worker so tests and demos run anywhere.
- Real model providers plug in as adapters (see
  :class:`CallableWorkerAdapter`). They are never required.
- A worker only ever receives its task packet. Credentials, if a provider
  needs them, live inside the adapter the operator constructs — they are
  never placed in a packet, never logged, and never shared beyond the
  task's scope.
- Budgets are hard caps in integer credits, checked *before* a task runs
  (via ``estimate_cost``) and again when its result returns. A run that
  would exceed its cap stops and logs a ledger event instead of spending.
"""
import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Callable, Protocol, runtime_checkable


def _canonical_hash(data: dict) -> str:
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


@dataclass(frozen=True)
class TaskPacket:
    """Everything a worker is allowed to know about its task."""

    task_id: str
    goal: str
    title: str
    role: str
    agent_id: str
    constraints: tuple = ()
    budget_credits: int = 0  # hard cap for this task alone
    deadline: str = ""  # ISO-8601 string, or "" for none
    seed: str = "captain650"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["constraints"] = list(self.constraints)
        return data

    @property
    def hash(self) -> str:
        return _canonical_hash(self.to_dict())


@dataclass(frozen=True)
class ResultPacket:
    """What a worker returns: output, evidence, and the actual cost."""

    task_id: str
    agent_id: str
    role: str
    worker: str
    output: str
    evidence: tuple = ()
    cost_credits: int = 0

    def to_dict(self) -> dict:
        data = asdict(self)
        data["evidence"] = list(self.evidence)
        return data

    @property
    def hash(self) -> str:
        return _canonical_hash(self.to_dict())


@runtime_checkable
class Worker(Protocol):
    """The adapter contract every model-backed worker must satisfy."""

    name: str

    def estimate_cost(self, task: TaskPacket) -> int:
        """Credits this task will cost. Checked against the cap pre-run."""
        ...

    def run(self, task: TaskPacket) -> ResultPacket:
        """Execute one task packet and report output, evidence, cost."""
        ...


class Budget:
    """A hard spending cap, accounted in integer credits."""

    def __init__(self, limit_credits: int):
        if limit_credits < 0:
            raise ValueError("budget limit must not be negative")
        self.limit_credits = limit_credits
        self.spent_credits = 0

    @property
    def remaining_credits(self) -> int:
        return self.limit_credits - self.spent_credits

    def can_afford(self, cost_credits: int) -> bool:
        return 0 <= cost_credits <= self.remaining_credits

    def charge(self, cost_credits: int) -> None:
        if not self.can_afford(cost_credits):
            raise ValueError(
                f"charge of {cost_credits} credits exceeds remaining "
                f"budget of {self.remaining_credits} credits")
        self.spent_credits += cost_credits

    def to_dict(self) -> dict:
        return {"limit_credits": self.limit_credits,
                "spent_credits": self.spent_credits,
                "remaining_credits": self.remaining_credits}


class MockWorker:
    """Deterministic dry-run worker: no model, no keys, no network.

    The same task packet always produces the same result packet and cost,
    so the whole swarm pipeline is reproducible and testable offline.
    """

    name = "mock"

    def estimate_cost(self, task: TaskPacket) -> int:
        digest = hashlib.sha256(task.hash.encode()).digest()
        return 5 + digest[0] % 11  # 5..15 credits, deterministic

    def run(self, task: TaskPacket) -> ResultPacket:
        return ResultPacket(
            task_id=task.task_id,
            agent_id=task.agent_id,
            role=task.role,
            worker=self.name,
            output=(f"[mock:{task.role}] {task.title} — "
                    f"dry-run result for goal: {task.goal}"),
            evidence=(f"task_packet_sha256:{task.hash}",
                      "deterministic mock worker; no model was called"),
            cost_credits=self.estimate_cost(task),
        )


@dataclass
class CallableWorkerAdapter:
    """Adapt any callable into a worker — this is how real models plug in.

    ``fn`` receives only the :class:`TaskPacket` and returns either a
    :class:`ResultPacket` or an ``(output, evidence, cost_credits)`` tuple.
    If the provider needs credentials, the operator closes over them when
    constructing the adapter; they never enter a packet or the ledger.
    ``estimate`` should return an honest upper bound: the orchestrator
    refuses to start a task whose estimate exceeds the remaining budget,
    and rejects a result whose actual cost exceeds the cap.
    """

    name: str
    fn: Callable
    estimate: Callable = field(default=lambda task: 10)

    def estimate_cost(self, task: TaskPacket) -> int:
        return int(self.estimate(task))

    def run(self, task: TaskPacket) -> ResultPacket:
        result = self.fn(task)
        if isinstance(result, ResultPacket):
            return result
        output, evidence, cost = result
        return ResultPacket(
            task_id=task.task_id, agent_id=task.agent_id, role=task.role,
            worker=self.name, output=str(output),
            evidence=tuple(evidence), cost_credits=int(cost))
