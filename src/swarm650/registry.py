"""Worker plugin registry: public descriptions, never trust (v0.9).

``registry/workers.json`` is a public, reviewable catalogue of worker
adapters: name, kind, capabilities, roles served, cost model, endpoint
policy and maintainer. Anyone can propose a new entry by pull request,
exactly like a board goal.

Honest scope — what a registry entry does and does not do:

- It **describes** a worker. It never grants trust, never loads code,
  and never carries credentials. Validation rejects secrets-shaped
  field names and secret-shaped values (API-key patterns, PEM headers,
  bearer tokens, URLs with embedded passwords, ``key=value`` secret
  assignments) anywhere in an entry.
- Only the two built-in kinds can be constructed from the registry by
  this code (``builtin-dry-run`` -> :class:`MockWorker`,
  ``local-model`` -> :class:`LocalModelWorker`). Any other kind is a
  description an operator reads before constructing the adapter in
  their own code; the registry itself executes nothing.
- Selection respects the existing hard rules and cannot weaken them:
  a worker whose cheapest task exceeds the budget is not selected, a
  non-loopback endpoint is refused unless the operator explicitly
  opts in (and the entry's policy allows opt-in at all), and the
  orchestrator still checks every task's estimated and actual cost
  against the budget cap before charging anything. A registry entry
  claiming a low cost does not make the cap go away — overcharging
  results are rejected unpaid, as since v0.3.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from .agents import ROLES
from .export import SECRET_FIELD_MARKERS
from .workers import LocalModelWorker, MockWorker

REGISTRY_FORMAT = "captain650-swarm-worker-registry/1"
DEFAULT_REGISTRY = "registry/workers.json"

WORKER_KINDS = ("builtin-dry-run", "local-model", "callable-adapter",
                "remote-model")
CONSTRUCTIBLE_KINDS = ("builtin-dry-run", "local-model")
NETWORK_POLICIES = ("none", "operator-endpoint")

_ENTRY_FIELDS = {"name", "kind", "description", "capabilities",
                 "roles", "cost_model", "endpoint_policy",
                 "maintainer", "implementation", "needs_operator_key"}
_COST_FIELDS = {"type", "min_credits_per_task", "max_credits_per_task",
                "note"}
_POLICY_FIELDS = {"network", "loopback_only", "remote_requires_opt_in",
                  "default_endpoint", "note"}
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}

# Values that must never appear in a public registry entry (or a task
# template). Field *names* are checked against SECRET_FIELD_MARKERS
# from export.py, so the two scans cannot drift apart.
_SECRET_VALUE_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:sk|pk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{16,}"),
    re.compile(r"(?i)\b(?:api[_-]?key|password|passwd|secret|token)"
               r"\s*[:=]\s*\S+"),
    re.compile(r"://[^/\s:@]+:[^/\s:@]+@"),  # URL with embedded password
)


def assert_no_secrets(obj, path="$"):
    """Raise ValueError on secrets-shaped field names or values.

    Shared by the worker registry and the task template library: both
    are public data files, so neither may carry a credential, even by
    accident.
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            lowered = str(key).lower()
            for marker in SECRET_FIELD_MARKERS:
                if marker in lowered:
                    raise ValueError(
                        f"secrets-shaped field {path}.{key} is not "
                        f"allowed in public data")
            assert_no_secrets(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for i, value in enumerate(obj):
            assert_no_secrets(value, f"{path}[{i}]")
    elif isinstance(obj, str):
        for pattern in _SECRET_VALUE_PATTERNS:
            if pattern.search(obj):
                raise ValueError(
                    f"secret-shaped value at {path} is not allowed "
                    f"in public data")


def _check_string(value, what, max_len):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what} must be a non-empty string")
    if len(value) > max_len:
        raise ValueError(f"{what} is longer than {max_len} characters")


def _check_string_list(value, what, max_items, max_len):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{what} must be a non-empty list")
    if len(value) > max_items:
        raise ValueError(f"{what} has more than {max_items} items")
    for item in value:
        _check_string(item, f"{what} item", max_len)
    if len(set(value)) != len(value):
        raise ValueError(f"{what} contains duplicates")


def _validate_cost_model(cost, name):
    if not isinstance(cost, dict):
        raise ValueError(f"worker {name!r}: cost_model must be an object")
    unknown = set(cost) - _COST_FIELDS
    if unknown:
        raise ValueError(
            f"worker {name!r}: unknown cost_model fields {sorted(unknown)}")
    _check_string(cost.get("type"), f"worker {name!r} cost_model.type", 64)
    for field in ("min_credits_per_task", "max_credits_per_task"):
        value = cost.get(field)
        if value is not None and (not isinstance(value, int)
                                  or isinstance(value, bool)
                                  or value < 0):
            raise ValueError(
                f"worker {name!r}: cost_model.{field} must be a "
                f"non-negative integer or null")
    low, high = (cost.get("min_credits_per_task"),
                 cost.get("max_credits_per_task"))
    if low is not None and high is not None and low > high:
        raise ValueError(
            f"worker {name!r}: cost_model min exceeds max")
    if "note" in cost:
        _check_string(cost["note"], f"worker {name!r} cost_model.note", 500)


def _validate_endpoint_policy(policy, name):
    if not isinstance(policy, dict):
        raise ValueError(
            f"worker {name!r}: endpoint_policy must be an object")
    unknown = set(policy) - _POLICY_FIELDS
    if unknown:
        raise ValueError(
            f"worker {name!r}: unknown endpoint_policy fields "
            f"{sorted(unknown)}")
    if policy.get("network") not in NETWORK_POLICIES:
        raise ValueError(
            f"worker {name!r}: endpoint_policy.network must be one "
            f"of {NETWORK_POLICIES}")
    for field in ("loopback_only", "remote_requires_opt_in"):
        if not isinstance(policy.get(field), bool):
            raise ValueError(
                f"worker {name!r}: endpoint_policy.{field} must be "
                f"true or false")
    if policy["network"] == "none" and "default_endpoint" in policy:
        raise ValueError(
            f"worker {name!r}: a no-network worker cannot declare a "
            f"default_endpoint")
    endpoint = policy.get("default_endpoint")
    if endpoint is not None:
        _check_string(endpoint,
                      f"worker {name!r} default_endpoint", 300)
        parsed = urlparse(endpoint)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError(
                f"worker {name!r}: default_endpoint must be an "
                f"http(s) URL")
        if (policy["loopback_only"]
                and parsed.hostname not in _LOOPBACK_HOSTS):
            raise ValueError(
                f"worker {name!r}: loopback_only policy with a "
                f"non-loopback default_endpoint is inconsistent")
    if "note" in policy:
        _check_string(policy["note"],
                      f"worker {name!r} endpoint_policy.note", 500)


def validate_registry(registry) -> dict:
    """Validate a registry dict; return it unchanged or raise ValueError."""
    if not isinstance(registry, dict):
        raise ValueError("registry must be a JSON object")
    assert_no_secrets(registry)
    if registry.get("format") != REGISTRY_FORMAT:
        raise ValueError(
            f"registry format must be {REGISTRY_FORMAT!r}")
    version = registry.get("version")
    if not isinstance(version, int) or isinstance(version, bool) \
            or version < 1:
        raise ValueError("registry version must be a positive integer")
    workers = registry.get("workers")
    if not isinstance(workers, list) or not workers:
        raise ValueError("registry workers must be a non-empty list")
    seen = set()
    for entry in workers:
        if not isinstance(entry, dict):
            raise ValueError("each registry worker must be an object")
        unknown = set(entry) - _ENTRY_FIELDS
        if unknown:
            raise ValueError(
                f"unknown registry fields {sorted(unknown)}; allowed: "
                f"{sorted(_ENTRY_FIELDS)}")
        missing = _ENTRY_FIELDS - set(entry)
        if missing:
            raise ValueError(
                f"registry entry missing fields {sorted(missing)}")
        name = entry["name"]
        if not isinstance(name, str) or not _NAME_RE.match(name):
            raise ValueError(
                f"worker name {name!r} must be a lowercase slug")
        if name in seen:
            raise ValueError(f"duplicate worker name {name!r}")
        seen.add(name)
        if entry["kind"] not in WORKER_KINDS:
            raise ValueError(
                f"worker {name!r}: kind must be one of {WORKER_KINDS}")
        _check_string(entry["description"],
                      f"worker {name!r} description", 1000)
        _check_string_list(entry["capabilities"],
                           f"worker {name!r} capabilities", 32, 64)
        _check_string_list(entry["roles"], f"worker {name!r} roles",
                           len(ROLES), 64)
        bad_roles = [r for r in entry["roles"] if r not in ROLES]
        if bad_roles:
            raise ValueError(
                f"worker {name!r}: unknown roles {bad_roles}; "
                f"roles are {list(ROLES)}")
        _validate_cost_model(entry["cost_model"], name)
        _validate_endpoint_policy(entry["endpoint_policy"], name)
        _check_string(entry["maintainer"],
                      f"worker {name!r} maintainer", 128)
        _check_string(entry["implementation"],
                      f"worker {name!r} implementation", 300)
        if not isinstance(entry["needs_operator_key"], bool):
            raise ValueError(
                f"worker {name!r}: needs_operator_key must be true "
                f"or false")
    return registry


def load_registry(path=DEFAULT_REGISTRY) -> dict:
    """Load and validate the registry JSON file at ``path``."""
    p = Path(path)
    if not p.exists():
        raise ValueError(f"worker registry not found: {path}")
    try:
        registry = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"worker registry is not valid JSON: {exc}")
    return validate_registry(registry)


def list_workers(registry, role=None, capability=None) -> list:
    """Registry entries (sorted by name), optionally filtered."""
    validate_registry(registry)
    if role is not None and role not in ROLES:
        raise ValueError(f"unknown role {role!r}; roles are {list(ROLES)}")
    entries = sorted(registry["workers"], key=lambda e: e["name"])
    if role is not None:
        entries = [e for e in entries if role in e["roles"]]
    if capability is not None:
        entries = [e for e in entries if capability in e["capabilities"]]
    return entries


def select_worker(registry, role=None, capability=None,
                  budget_credits=None, endpoint=None,
                  allow_remote=False, name=None) -> dict:
    """Pick one worker deterministically, respecting budget + endpoint.

    Filters: exact ``name``, ``role`` served, ``capability`` offered,
    cheapest task affordable within ``budget_credits``, and endpoint
    policy (a no-network worker takes no endpoint; a non-loopback
    endpoint needs explicit ``allow_remote`` opt-in and an entry whose
    policy permits opt-in). Survivors are ordered no-network first,
    then by name, so selection is deterministic and prefers the
    offline dry-run worker unless a capability rules it out.

    Selection is advice, not enforcement: the orchestrator's hard
    budget cap and the local-model loopback check still apply at run
    time, whatever the registry claims.
    """
    validate_registry(registry)
    if role is not None and role not in ROLES:
        raise ValueError(f"unknown role {role!r}; roles are {list(ROLES)}")
    if budget_credits is not None and budget_credits < 0:
        raise ValueError("budget_credits must not be negative")
    endpoint_host = None
    if endpoint is not None:
        parsed = urlparse(endpoint)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError(f"endpoint must be an http(s) URL: {endpoint!r}")
        endpoint_host = parsed.hostname

    candidates, excluded = [], []
    for entry in sorted(registry["workers"], key=lambda e: e["name"]):
        reasons = []
        if name is not None and entry["name"] != name:
            reasons.append(f"not the requested worker {name!r}")
        if role is not None and role not in entry["roles"]:
            reasons.append(f"does not serve role {role!r}")
        if capability is not None \
                and capability not in entry["capabilities"]:
            reasons.append(f"does not offer capability {capability!r}")
        if budget_credits is not None:
            cheapest = entry["cost_model"].get("min_credits_per_task")
            if cheapest is not None and cheapest > budget_credits:
                reasons.append(
                    f"cheapest task ({cheapest} credits) exceeds "
                    f"budget ({budget_credits} credits)")
        if endpoint_host is not None:
            policy = entry["endpoint_policy"]
            if policy["network"] == "none":
                reasons.append("takes no endpoint (no-network worker)")
            elif endpoint_host not in _LOOPBACK_HOSTS:
                if policy["loopback_only"] \
                        and not policy["remote_requires_opt_in"]:
                    reasons.append(
                        "loopback-only policy; remote endpoint refused")
                elif not allow_remote:
                    reasons.append(
                        "non-loopback endpoint requires explicit "
                        "allow_remote opt-in")
        if reasons:
            excluded.append({"name": entry["name"], "reasons": reasons})
        else:
            candidates.append(entry)
    if not candidates:
        detail = "; ".join(
            f"{e['name']}: {', '.join(e['reasons'])}" for e in excluded)
        raise ValueError(f"no registered worker matches ({detail})")
    candidates.sort(key=lambda e: (
        e["endpoint_policy"]["network"] != "none", e["name"]))
    selected = candidates[0]
    return {
        "selected": selected,
        "constructible_here": selected["kind"] in CONSTRUCTIBLE_KINDS,
        "role": role,
        "capability": capability,
        "budget_credits": budget_credits,
        "endpoint": endpoint,
        "allow_remote": allow_remote,
        "candidates": [e["name"] for e in candidates],
        "excluded": excluded,
        "note": "A registry listing describes a worker; it grants no "
                "trust and loads no code. The hard budget cap and "
                "loopback policy are still enforced at run time.",
    }


def build_worker(entry, model="llama3.1", endpoint=None, timeout=60,
                 allow_remote=False):
    """Construct a built-in worker from its registry entry.

    Only ``builtin-dry-run`` and ``local-model`` entries can be built
    here. Other kinds raise: the operator constructs those adapters
    in their own code (credentials, if any, live there — never in the
    registry). ``endpoint`` defaults to the entry's declared
    ``default_endpoint``; the loopback rule is enforced again by
    :class:`LocalModelWorker` itself.
    """
    kind = entry.get("kind")
    if kind == "builtin-dry-run":
        if endpoint is not None:
            raise ValueError(
                f"worker {entry.get('name')!r} is a no-network "
                f"dry-run worker and takes no endpoint")
        return MockWorker()
    if kind == "local-model":
        endpoint = endpoint or entry["endpoint_policy"].get(
            "default_endpoint") or "http://localhost:11434/v1"
        return LocalModelWorker(model=model, endpoint=endpoint,
                                timeout=timeout,
                                allow_remote=allow_remote)
    raise ValueError(
        f"worker {entry.get('name')!r} (kind {kind!r}) is described "
        f"in the registry but not constructible here; an operator "
        f"builds that adapter in their own code — the registry "
        f"never loads code or holds credentials")
