"""Task template library: versioned public plans (v0.9).

``templates/tasks.json`` holds reusable task plans — research brief,
code review, test plan, doc draft, audit checklist — each a role
sequence with budget guidance and acceptance criteria. Templates are
data, validated like the worker registry (including the same
secrets scan: public data never carries a credential), and
deterministic: the same template + goal always instantiates the same
plan, identified by the template's SHA-256.

Instantiating a template only *prints* a plan; nothing is recorded.
Running one (``template run``) is a real worker run: Captain650
assigns each step to a specialist agent, the budget cap is hard, and
a ``template_instantiated`` event — template ID, version and hash,
goal, budget, worker, acceptance criteria — is written to the public
ledger before the run starts, so anyone can see exactly which
versioned plan produced which result packets.

Honest scope: acceptance criteria are recorded publicly and the
reviewer/auditor vote still decides acceptance; the deterministic
mock worker does not evaluate the criteria (it is a dry-run), and no
template can bypass the budget cap, the vote, or Captain650.
"""
import hashlib
import json
import re
from pathlib import Path

from .agents import ROLES
from .registry import assert_no_secrets

TEMPLATES_FORMAT = "captain650-swarm-task-templates/1"
DEFAULT_TEMPLATES = "templates/tasks.json"

_TEMPLATE_FIELDS = {"id", "version", "title", "description",
                    "goal_hint", "roles", "budget_guidance",
                    "acceptance_criteria", "constraints"}
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def _check_string(value, what, max_len):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what} must be a non-empty string")
    if len(value) > max_len:
        raise ValueError(f"{what} is longer than {max_len} characters")


def _check_string_list(value, what, max_items, max_len, allow_empty=False):
    if not isinstance(value, list) or (not value and not allow_empty):
        raise ValueError(f"{what} must be a "
                         f"{'' if allow_empty else 'non-empty '}list")
    if len(value) > max_items:
        raise ValueError(f"{what} has more than {max_items} items")
    for item in value:
        _check_string(item, f"{what} item", max_len)


def validate_templates(library) -> dict:
    """Validate a template library dict; return it or raise ValueError."""
    if not isinstance(library, dict):
        raise ValueError("template library must be a JSON object")
    assert_no_secrets(library)
    if library.get("format") != TEMPLATES_FORMAT:
        raise ValueError(
            f"template library format must be {TEMPLATES_FORMAT!r}")
    version = library.get("version")
    if not isinstance(version, int) or isinstance(version, bool) \
            or version < 1:
        raise ValueError(
            "template library version must be a positive integer")
    templates = library.get("templates")
    if not isinstance(templates, list) or not templates:
        raise ValueError("templates must be a non-empty list")
    seen = set()
    for template in templates:
        if not isinstance(template, dict):
            raise ValueError("each template must be an object")
        unknown = set(template) - _TEMPLATE_FIELDS
        if unknown:
            raise ValueError(
                f"unknown template fields {sorted(unknown)}; "
                f"allowed: {sorted(_TEMPLATE_FIELDS)}")
        missing = _TEMPLATE_FIELDS - set(template)
        if missing:
            raise ValueError(
                f"template missing fields {sorted(missing)}")
        tid = template["id"]
        if not isinstance(tid, str) or not _ID_RE.match(tid):
            raise ValueError(f"template id {tid!r} must be a "
                             f"lowercase slug")
        if tid in seen:
            raise ValueError(f"duplicate template id {tid!r}")
        seen.add(tid)
        tversion = template["version"]
        if not isinstance(tversion, int) \
                or isinstance(tversion, bool) or tversion < 1:
            raise ValueError(
                f"template {tid!r}: version must be a positive integer")
        _check_string(template["title"], f"template {tid!r} title", 120)
        _check_string(template["description"],
                      f"template {tid!r} description", 1000)
        _check_string(template["goal_hint"],
                      f"template {tid!r} goal_hint", 300)
        steps = template["roles"]
        if not isinstance(steps, list) or not steps:
            raise ValueError(
                f"template {tid!r}: roles must be a non-empty list")
        if len(steps) > 32:
            raise ValueError(
                f"template {tid!r}: more than 32 role steps")
        for step in steps:
            if not isinstance(step, dict) \
                    or set(step) != {"role", "task"}:
                raise ValueError(
                    f"template {tid!r}: each role step must be an "
                    f"object with exactly role and task")
            if step["role"] not in ROLES:
                raise ValueError(
                    f"template {tid!r}: unknown role "
                    f"{step['role']!r}; roles are {list(ROLES)}")
            _check_string(step["task"],
                          f"template {tid!r} step task", 300)
        guidance = template["budget_guidance"]
        if not isinstance(guidance, dict) or set(guidance) != {
                "suggested_credits", "minimum_credits", "note"}:
            raise ValueError(
                f"template {tid!r}: budget_guidance must have "
                f"suggested_credits, minimum_credits and note")
        for field in ("suggested_credits", "minimum_credits"):
            value = guidance[field]
            if not isinstance(value, int) \
                    or isinstance(value, bool) or value <= 0:
                raise ValueError(
                    f"template {tid!r}: budget_guidance.{field} "
                    f"must be a positive integer")
        if guidance["suggested_credits"] < guidance["minimum_credits"]:
            raise ValueError(
                f"template {tid!r}: suggested budget is below the "
                f"minimum budget")
        _check_string(guidance["note"],
                      f"template {tid!r} budget note", 500)
        _check_string_list(template["acceptance_criteria"],
                           f"template {tid!r} acceptance_criteria",
                           16, 300)
        _check_string_list(template["constraints"],
                           f"template {tid!r} constraints",
                           16, 300, allow_empty=True)
    return library


def load_templates(path=DEFAULT_TEMPLATES) -> dict:
    """Load and validate the template library JSON file at ``path``."""
    p = Path(path)
    if not p.exists():
        raise ValueError(f"task template library not found: {path}")
    try:
        library = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"task template library is not valid JSON: {exc}")
    return validate_templates(library)


def list_templates(library) -> list:
    """Template summaries sorted by ID (deterministic)."""
    validate_templates(library)
    return [{
        "id": t["id"],
        "version": t["version"],
        "title": t["title"],
        "description": t["description"],
        "steps": len(t["roles"]),
        "roles": [step["role"] for step in t["roles"]],
        "suggested_credits":
            t["budget_guidance"]["suggested_credits"],
        "minimum_credits": t["budget_guidance"]["minimum_credits"],
        "template_sha256": template_hash(t),
    } for t in sorted(library["templates"], key=lambda t: t["id"])]


def get_template(library, template_id) -> dict:
    """One template by ID, or ValueError naming the available IDs."""
    validate_templates(library)
    for template in library["templates"]:
        if template["id"] == template_id:
            return template
    available = sorted(t["id"] for t in library["templates"])
    raise ValueError(
        f"unknown template {template_id!r}; available: {available}")


def template_hash(template) -> str:
    """SHA-256 of the template's canonical JSON — its public identity."""
    payload = json.dumps(template, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def instantiate(template, goal) -> dict:
    """Instantiate a template for a goal into a deterministic plan.

    Pure function: same template + same goal, same plan, every time.
    Nothing is written anywhere; recording happens when the plan is
    run (see :func:`run_template`).
    """
    _check_string(goal, "goal", 1000)
    return {
        "template_id": template["id"],
        "template_version": template["version"],
        "template_sha256": template_hash(template),
        "title": template["title"],
        "goal": goal,
        "tasks": [{"role": step["role"], "title": step["task"]}
                  for step in template["roles"]],
        "budget_guidance": dict(template["budget_guidance"]),
        "acceptance_criteria": list(template["acceptance_criteria"]),
        "constraints": list(template["constraints"]),
    }


def run_template(library, template_id, goal, budget_credits=None,
                 worker=None, worker_selection=None, agents=10000,
                 ledger_path="transparency/ledger.jsonl",
                 extra_constraints=(), deadline="") -> dict:
    """Run a template through Captain650 under a hard budget cap.

    The ``template_instantiated`` ledger event (template ID, version,
    hash, goal, budget, worker, acceptance criteria) is appended
    before the run starts; the result packets and decision follow in
    the same chain. Budget defaults to the template's suggested
    credits; an explicit budget below the template minimum is allowed
    — the cap will simply stop the run and log ``budget_exceeded``,
    which is the honest outcome, recorded like everything else.
    """
    from .orchestrator import Captain650  # lazy: avoids import cycle

    template = get_template(library, template_id)
    plan = instantiate(template, goal)
    if budget_credits is None:
        budget_credits = plan["budget_guidance"]["suggested_credits"]
    if budget_credits < 0:
        raise ValueError("budget_credits must not be negative")
    captain = Captain650(agents, ledger_path)
    result = captain.run_goal_with_workers(
        goal,
        budget_credits=budget_credits,
        worker=worker,
        constraints=tuple(plan["constraints"]) + tuple(extra_constraints),
        deadline=deadline,
        task_plan=[(t["role"], t["title"]) for t in plan["tasks"]],
        template={
            "template_id": plan["template_id"],
            "template_version": plan["template_version"],
            "template_sha256": plan["template_sha256"],
            "acceptance_criteria": plan["acceptance_criteria"],
            "budget_guidance": plan["budget_guidance"],
        },
        worker_selection=worker_selection)
    result["template"] = {
        "id": plan["template_id"],
        "version": plan["template_version"],
        "sha256": plan["template_sha256"],
        "planned_tasks": len(plan["tasks"]),
    }
    return result
