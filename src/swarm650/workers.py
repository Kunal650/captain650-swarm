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


class WorkerError(Exception):
    """A worker failed gracefully: unreachable, timeout, bad reply.

    The orchestrator catches this, logs a ``worker_error`` ledger
    event, and stops the run without spending — a dead local model
    must never crash the swarm or silently eat budget.
    """


# ---------------------------------------------------------------------
# Local-model adapter example (v0.6)
#
# Talks to an OpenAI-compatible chat endpoint running on the
# operator's own machine (e.g. Ollama at http://localhost:11434/v1).
# Honest scope, exactly what leaves the machine:
#
# - The ONLY network destination is the endpoint the operator
#   configures here. By default the host must be loopback
#   (localhost / 127.0.0.1 / ::1); a non-loopback endpoint is refused
#   unless the operator explicitly passes allow_remote=True.
# - What is sent there: the task packet's goal, title, role and
#   constraints as a chat prompt, plus the model name. Nothing else —
#   no ledger, no roster, no other tasks.
# - An api_key is optional (local servers usually need none). If the
#   operator sets one it is sent as an Authorization header to that
#   endpoint only; it never enters a packet, the ledger, or evidence.
# - This worker is never required: the default is still MockWorker,
#   and nothing in the test suite touches the network (the HTTP layer
#   is injectable via ``transport`` and mocked in tests).
# ---------------------------------------------------------------------
import json as _json
import math as _math
import urllib.error as _urlerror
import urllib.parse as _urlparse
import urllib.request as _urlrequest

_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _urllib_transport(url, payload, timeout, headers):
    """Default transport: stdlib urllib POST of JSON, JSON reply."""
    request = _urlrequest.Request(
        url, data=_json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST")
    try:
        with _urlrequest.urlopen(request, timeout=timeout) as response:
            return _json.loads(response.read().decode("utf-8"))
    except (_urlerror.URLError, TimeoutError, OSError) as exc:
        raise WorkerError(f"local model endpoint unreachable: {exc}") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise WorkerError(f"local model returned non-JSON: {exc}") from exc


class LocalModelWorker:
    """Worker adapter for a local OpenAI-compatible endpoint.

    ``endpoint`` is the operator-configured base URL, e.g.
    ``http://localhost:11434/v1`` for Ollama. Credits are a local
    accounting unit, not money: 1 credit per started 1,000 characters
    of prompt plus output, with the estimate reserving room for the
    full ``max_tokens`` reply so the actual cost cannot exceed the
    estimate unless the server reports usage beyond what was asked.
    """

    name = "local-model"

    def __init__(self, model="llama3.1",
                 endpoint="http://localhost:11434/v1",
                 timeout=60, max_tokens=512, api_key=None,
                 allow_remote=False, transport=None):
        parsed = _urlparse.urlparse(endpoint)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError(f"endpoint must be an http(s) URL: {endpoint!r}")
        if parsed.hostname not in _LOOPBACK_HOSTS and not allow_remote:
            raise ValueError(
                f"refusing non-loopback endpoint {parsed.hostname!r}: "
                "this adapter is for a model on your own machine; "
                "pass allow_remote=True only if you mean it")
        self.model = model
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout
        self.max_tokens = max_tokens
        self._api_key = api_key
        self._transport = transport or _urllib_transport

    @property
    def url(self) -> str:
        if self.endpoint.endswith("/chat/completions"):
            return self.endpoint
        return self.endpoint + "/chat/completions"

    def _prompt(self, task: TaskPacket) -> str:
        lines = [f"Goal: {task.goal}",
                 f"Your role: {task.role}",
                 f"Task: {task.title}"]
        if task.constraints:
            lines.append("Constraints: " + "; ".join(task.constraints))
        if task.deadline:
            lines.append(f"Deadline: {task.deadline}")
        lines.append("Do the task. Be concrete and brief.")
        return "\n".join(lines)

    def estimate_cost(self, task: TaskPacket) -> int:
        prompt_units = _math.ceil(len(self._prompt(task)) / 1000)
        # Reserve ~4 characters per output token at the same rate.
        output_units = _math.ceil(self.max_tokens * 4 / 1000)
        return max(1, prompt_units + output_units)

    def run(self, task: TaskPacket) -> ResultPacket:
        prompt = self._prompt(task)
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system",
                 "content": "You are one specialist agent in the "
                            "Captain650 Swarm. Do only your task."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "max_tokens": self.max_tokens,
        }
        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        reply = self._transport(self.url, payload, self.timeout, headers)
        try:
            output = reply["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise WorkerError(
                f"local model reply has no choices[0].message.content: "
                f"{str(reply)[:200]}") from exc
        if not isinstance(output, str) or not output.strip():
            raise WorkerError("local model returned an empty reply")
        usage = reply.get("usage") or {}
        total_tokens = usage.get("total_tokens")
        if isinstance(total_tokens, (int, float)) and total_tokens > 0:
            cost = max(1, _math.ceil(total_tokens * 4 / 1000))
            evidence_usage = f"usage_total_tokens:{int(total_tokens)}"
        else:
            cost = max(1, _math.ceil((len(prompt) + len(output)) / 1000))
            evidence_usage = "usage not reported; cost from character count"
        host = _urlparse.urlparse(self.endpoint).hostname
        return ResultPacket(
            task_id=task.task_id, agent_id=task.agent_id, role=task.role,
            worker=self.name, output=output.strip(),
            evidence=(f"task_packet_sha256:{task.hash}",
                      f"local_model:{self.model}@{host}",
                      evidence_usage),
            cost_credits=cost)
