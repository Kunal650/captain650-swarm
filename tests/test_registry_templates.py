import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from swarm650.cli import main
from swarm650.ledger import verify
from swarm650.registry import (assert_no_secrets, build_worker,
                               list_workers, load_registry,
                               select_worker, validate_registry)
from swarm650.templates import (get_template, instantiate,
                                list_templates, load_templates,
                                run_template, template_hash,
                                validate_templates)
from swarm650.workers import LocalModelWorker, MockWorker

ROOT = Path(__file__).resolve().parent.parent


def shipped_registry():
    return load_registry(ROOT / "registry" / "workers.json")


def shipped_library():
    return load_templates(ROOT / "templates" / "tasks.json")


def remote_entry():
    """A described-but-not-constructible remote worker entry."""
    return {
        "name": "example-remote",
        "kind": "remote-model",
        "description": "Example third-party model worker, described "
                       "only; an operator builds the adapter.",
        "capabilities": ["model", "remote"],
        "roles": ["researcher", "documenter"],
        "cost_model": {"type": "per-task", "min_credits_per_task": 20,
                       "max_credits_per_task": 60,
                       "note": "Operator accounting credits."},
        "endpoint_policy": {"network": "operator-endpoint",
                            "loopback_only": False,
                            "remote_requires_opt_in": True,
                            "note": "Prompts leave the machine."},
        "maintainer": "example-maintainer",
        "implementation": "operator code (not in this repo)",
        "needs_operator_key": True,
    }


class TestRegistryValidation(unittest.TestCase):
    def test_shipped_registry_is_valid_and_honest(self):
        registry = shipped_registry()
        names = [w["name"] for w in list_workers(registry)]
        self.assertEqual(names, ["local-model", "mock"])
        by_name = {w["name"]: w for w in registry["workers"]}
        self.assertEqual(by_name["mock"]["kind"], "builtin-dry-run")
        self.assertEqual(
            by_name["mock"]["endpoint_policy"]["network"], "none")
        self.assertEqual(by_name["local-model"]["kind"], "local-model")
        self.assertTrue(
            by_name["local-model"]["endpoint_policy"]["loopback_only"])
        self.assertFalse(by_name["mock"]["needs_operator_key"])
        self.assertFalse(by_name["local-model"]["needs_operator_key"])

    def test_secret_fields_and_values_rejected(self):
        base = shipped_registry()
        bad = copy.deepcopy(base)
        bad["workers"][0]["api_key"] = "whatever"
        with self.assertRaises(ValueError):
            validate_registry(bad)
        for poison in ("sk-1234567890abcdefghij",
                       "ghp_1234567890abcdefghijklmnopqrst",
                       "AKIA1234567890ABCDEF",
                       "-----BEGIN PRIVATE KEY-----",
                       "Bearer abcdefghijklmnop1234",
                       "https://user:hunter2@example.com/v1",
                       "password=hunter2"):
            bad = copy.deepcopy(base)
            bad["workers"][0]["description"] = f"see {poison}"
            with self.assertRaises(ValueError, msg=poison):
                validate_registry(bad)
        with self.assertRaises(ValueError):
            assert_no_secrets({"nested": [{"token": "x"}]})

    def test_malformed_entries_rejected(self):
        base = shipped_registry()
        cases = []
        bad = copy.deepcopy(base); bad["format"] = "nope"; cases.append(bad)
        bad = copy.deepcopy(base); bad["workers"] = []; cases.append(bad)
        bad = copy.deepcopy(base)
        bad["workers"].append(copy.deepcopy(bad["workers"][0]))
        cases.append(bad)  # duplicate name
        bad = copy.deepcopy(base)
        bad["workers"][0]["kind"] = "magic"; cases.append(bad)
        bad = copy.deepcopy(base)
        bad["workers"][0]["roles"] = ["wizard"]; cases.append(bad)
        bad = copy.deepcopy(base)
        bad["workers"][0]["surprise"] = True; cases.append(bad)
        bad = copy.deepcopy(base)
        del bad["workers"][0]["maintainer"]; cases.append(bad)
        bad = copy.deepcopy(base)
        bad["workers"][0]["cost_model"]["min_credits_per_task"] = 99
        cases.append(bad)  # min > max
        bad = copy.deepcopy(base)
        local = [w for w in bad["workers"]
                 if w["name"] == "local-model"][0]
        local["endpoint_policy"]["default_endpoint"] = \
            "https://example.com/v1"
        cases.append(bad)  # loopback_only but remote default
        for i, case in enumerate(cases):
            with self.assertRaises(ValueError, msg=f"case {i}"):
                validate_registry(case)


class TestRegistrySelection(unittest.TestCase):
    def test_select_by_role_prefers_offline_mock(self):
        selection = select_worker(shipped_registry(),
                                  role="researcher", budget_credits=100)
        self.assertEqual(selection["selected"]["name"], "mock")
        self.assertTrue(selection["constructible_here"])
        self.assertEqual(selection["candidates"],
                         ["mock", "local-model"])

    def test_select_by_capability(self):
        selection = select_worker(shipped_registry(),
                                  capability="model")
        self.assertEqual(selection["selected"]["name"], "local-model")
        with self.assertRaises(ValueError):
            select_worker(shipped_registry(), capability="telepathy")
        with self.assertRaises(ValueError):
            select_worker(shipped_registry(), role="wizard")

    def test_budget_excludes_unaffordable_workers(self):
        registry = shipped_registry()
        registry["workers"].append(remote_entry())
        # Cheapest remote task is 20 > budget 10; mock (5) still fits.
        selection = select_worker(registry, capability="model",
                                  budget_credits=10)
        self.assertEqual(selection["selected"]["name"], "local-model")
        excluded = {e["name"]: e["reasons"]
                    for e in selection["excluded"]}
        self.assertTrue(any("budget" in r
                            for r in excluded["example-remote"]))
        with self.assertRaises(ValueError):
            select_worker(registry, name="example-remote",
                          budget_credits=10)
        with self.assertRaises(ValueError):
            select_worker(registry, budget_credits=-1)

    def test_endpoint_policy_enforced_in_selection(self):
        registry = shipped_registry()
        # Remote endpoint, no opt-in: refused for local-model, and the
        # no-network mock takes no endpoint at all.
        with self.assertRaises(ValueError):
            select_worker(registry, capability="model",
                          endpoint="https://example.com/v1")
        # Explicit opt-in + policy allows it: selected.
        selection = select_worker(registry, capability="model",
                                  endpoint="https://example.com/v1",
                                  allow_remote=True)
        self.assertEqual(selection["selected"]["name"], "local-model")
        # Loopback endpoint needs no opt-in.
        selection = select_worker(
            registry, capability="model",
            endpoint="http://localhost:11434/v1")
        self.assertEqual(selection["selected"]["name"], "local-model")
        # Endpoint given to the no-network mock: refused.
        with self.assertRaises(ValueError):
            select_worker(registry, name="mock",
                          endpoint="http://localhost:11434/v1")
        with self.assertRaises(ValueError):
            select_worker(registry, endpoint="not a url")

    def test_build_worker_only_for_builtin_kinds(self):
        registry = shipped_registry()
        by_name = {w["name"]: w for w in registry["workers"]}
        self.assertIsInstance(build_worker(by_name["mock"]), MockWorker)
        local = build_worker(by_name["local-model"])
        self.assertIsInstance(local, LocalModelWorker)
        self.assertEqual(local.endpoint, "http://localhost:11434/v1")
        with self.assertRaises(ValueError):
            build_worker(by_name["mock"],
                         endpoint="http://localhost:11434/v1")
        with self.assertRaises(ValueError):
            build_worker(by_name["local-model"],
                         endpoint="https://example.com/v1")
        # Described kinds are never constructed from registry data.
        with self.assertRaises(ValueError):
            build_worker(remote_entry())


class TestTemplates(unittest.TestCase):
    def test_shipped_library_is_valid(self):
        library = shipped_library()
        summaries = list_templates(library)
        self.assertEqual(
            [t["id"] for t in summaries],
            ["audit-checklist", "code-review", "doc-draft",
             "research-brief", "test-plan"])
        for summary in summaries:
            # Suggested budget covers the mock worst case: 15/step.
            self.assertGreaterEqual(summary["suggested_credits"],
                                    15 * summary["steps"])
            self.assertLessEqual(summary["minimum_credits"],
                                 summary["suggested_credits"])

    def test_malformed_templates_rejected(self):
        base = shipped_library()
        cases = []
        bad = copy.deepcopy(base); bad["format"] = "nope"; cases.append(bad)
        bad = copy.deepcopy(base)
        bad["templates"].append(copy.deepcopy(bad["templates"][0]))
        cases.append(bad)  # duplicate id
        bad = copy.deepcopy(base)
        bad["templates"][0]["roles"][0]["role"] = "wizard"
        cases.append(bad)
        bad = copy.deepcopy(base)
        bad["templates"][0]["roles"] = []; cases.append(bad)
        bad = copy.deepcopy(base)
        bad["templates"][0]["budget_guidance"]["suggested_credits"] = 1
        cases.append(bad)  # suggested below minimum
        bad = copy.deepcopy(base)
        bad["templates"][0]["acceptance_criteria"] = []
        cases.append(bad)
        bad = copy.deepcopy(base)
        bad["templates"][0]["description"] = \
            "key is sk-1234567890abcdefghij"
        cases.append(bad)  # secret-shaped value
        bad = copy.deepcopy(base)
        bad["templates"][0]["surprise"] = True; cases.append(bad)
        for i, case in enumerate(cases):
            with self.assertRaises(ValueError, msg=f"case {i}"):
                validate_templates(case)
        with self.assertRaises(ValueError):
            get_template(base, "no-such-template")

    def test_instantiate_is_deterministic(self):
        library = shipped_library()
        template = get_template(library, "research-brief")
        plan_a = instantiate(template, "Goal X")
        plan_b = instantiate(template, "Goal X")
        self.assertEqual(plan_a, plan_b)
        self.assertEqual(plan_a["template_sha256"],
                         template_hash(template))
        self.assertEqual([t["role"] for t in plan_a["tasks"]],
                         ["planner", "researcher", "data",
                          "documenter", "reviewer"])
        with self.assertRaises(ValueError):
            instantiate(template, "   ")

    def test_run_template_records_instantiation_in_ledger(self):
        library = shipped_library()
        with tempfile.TemporaryDirectory() as d:
            ledger = Path(d) / "ledger.jsonl"
            result = run_template(
                library, "research-brief",
                "What makes a public AI swarm trustworthy?",
                ledger_path=ledger)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["completed_tasks"], 5)
            self.assertEqual(result["planned_tasks"], 5)
            self.assertLessEqual(result["budget"]["spent_credits"],
                                 result["budget"]["limit_credits"])
            ok, count = verify(ledger)
            self.assertTrue(ok)
            self.assertEqual(count, 13)
            entries = [json.loads(line) for line in
                       ledger.read_text().splitlines()]
            first = entries[0]
            self.assertEqual(first["event"], "template_instantiated")
            self.assertEqual(first["data"]["template_id"],
                             "research-brief")
            self.assertEqual(
                first["data"]["template_sha256"],
                result["template"]["sha256"])
            self.assertTrue(first["data"]["acceptance_criteria"])
            started = entries[1]
            self.assertEqual(started["event"], "worker_run_started")
            self.assertEqual(
                started["data"]["template"]["template_id"],
                "research-brief")
            self.assertEqual(len(started["data"]["task_plan"]), 5)
            decision = entries[-1]
            self.assertEqual(decision["event"], "decision")
            self.assertEqual(decision["data"]["template_id"],
                             "research-brief")
            # Workers never vote on their own template run.
            workers = {r["agent_id"] for r in result["results"]}
            self.assertTrue(workers.isdisjoint(result["voter_ids"]))

    def test_run_template_budget_cap_still_hard(self):
        library = shipped_library()
        with tempfile.TemporaryDirectory() as d:
            ledger = Path(d) / "ledger.jsonl"
            result = run_template(library, "research-brief", "Goal",
                                  budget_credits=10,
                                  ledger_path=ledger)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["stopped_reason"],
                             "budget_exceeded")
            self.assertLessEqual(result["budget"]["spent_credits"], 10)
            entries = [json.loads(line) for line in
                       ledger.read_text().splitlines()]
            self.assertEqual(entries[0]["event"],
                             "template_instantiated")
            self.assertIn("budget_exceeded",
                          [e["event"] for e in entries])


class TestRegistryTemplateCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_registry_cli(self):
        code, out, _ = self.run_cli(
            ["registry", "validate", "--registry",
             str(ROOT / "registry" / "workers.json")])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["valid"])
        code, out, _ = self.run_cli(
            ["registry", "list", "--capability", "model",
             "--registry", str(ROOT / "registry" / "workers.json")])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["count"], 1)
        code, out, _ = self.run_cli(
            ["registry", "select", "--role", "tester",
             "--budget", "100", "--registry",
             str(ROOT / "registry" / "workers.json")])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["selected"]["name"], "mock")
        code, _, err = self.run_cli(
            ["registry", "select", "--capability", "model",
             "--endpoint", "https://example.com/v1", "--registry",
             str(ROOT / "registry" / "workers.json")])
        self.assertEqual(code, 2)
        self.assertIn("allow_remote", err)

    def test_template_cli_and_registry_worker_run(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = str(Path(d) / "ledger.jsonl")
            code, out, _ = self.run_cli(
                ["template", "list", "--templates",
                 str(ROOT / "templates" / "tasks.json")])
            self.assertEqual(code, 0)
            self.assertEqual(len(json.loads(out)["templates"]), 5)
            code, out, _ = self.run_cli(
                ["template", "instantiate", "--id", "code-review",
                 "--goal", "Review the registry", "--templates",
                 str(ROOT / "templates" / "tasks.json")])
            self.assertEqual(code, 0)
            plan = json.loads(out)
            self.assertFalse(plan["recorded"])
            self.assertEqual(len(plan["tasks"]), 5)
            # Instantiate records nothing: no ledger was created.
            self.assertFalse(Path(ledger).exists())
            code, out, _ = self.run_cli(
                ["template", "run", "--id", "code-review",
                 "--goal", "Review the registry",
                 "--registry-worker", "mock",
                 "--registry", str(ROOT / "registry" / "workers.json"),
                 "--templates", str(ROOT / "templates" / "tasks.json"),
                 "--ledger", ledger])
            self.assertEqual(code, 0)
            result = json.loads(out)
            self.assertTrue(result["accepted"])
            entries = [json.loads(line) for line in
                       Path(ledger).read_text().splitlines()]
            started = [e for e in entries
                       if e["event"] == "worker_run_started"][0]
            self.assertEqual(
                started["data"]["worker_selection"]["selected"], "mock")
            code, _, err = self.run_cli(
                ["template", "run", "--id", "nope", "--goal", "x",
                 "--templates", str(ROOT / "templates" / "tasks.json"),
                 "--ledger", ledger])
            self.assertEqual(code, 2)
            self.assertIn("unknown template", err)

    def test_work_with_registry_worker(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = str(Path(d) / "ledger.jsonl")
            code, out, _ = self.run_cli(
                ["work", "--goal", "Design a public AI research lab",
                 "--budget", "100", "--registry-worker", "mock",
                 "--registry", str(ROOT / "registry" / "workers.json"),
                 "--ledger", ledger])
            self.assertEqual(code, 0)
            result = json.loads(out)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["completed_tasks"], 8)
            # Budget too small for the cheapest registered task:
            # selection refuses before anything runs or is logged.
            ledger2 = str(Path(d) / "ledger2.jsonl")
            code, _, err = self.run_cli(
                ["work", "--goal", "x", "--budget", "3",
                 "--registry-worker", "mock",
                 "--registry", str(ROOT / "registry" / "workers.json"),
                 "--ledger", ledger2])
            self.assertEqual(code, 2)
            self.assertIn("budget", err)
            self.assertFalse(Path(ledger2).exists())


if __name__ == "__main__":
    unittest.main()
