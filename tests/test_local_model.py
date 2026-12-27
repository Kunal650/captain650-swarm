import io
import json
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from swarm650 import workers
from swarm650.cli import main
from swarm650.ledger import verify
from swarm650.orchestrator import Captain650
from swarm650.workers import LocalModelWorker, TaskPacket, WorkerError


def make_task(**overrides):
    fields = dict(task_id="T01", goal="Build in public", title="Plan it",
                  role="planner", agent_id="A00001", budget_credits=100)
    fields.update(overrides)
    return TaskPacket(**fields)


def fake_reply(content="done: planned it", usage=None):
    reply = {"choices": [{"message": {"content": content}}]}
    if usage is not None:
        reply["usage"] = usage
    return reply


class TestLocalModelWorker(unittest.TestCase):
    def test_loopback_only_by_default(self):
        LocalModelWorker()  # localhost default is fine
        LocalModelWorker(endpoint="http://127.0.0.1:11434/v1")
        with self.assertRaises(ValueError):
            LocalModelWorker(endpoint="https://api.example.com/v1")
        # Explicit opt-in is the operator's decision.
        LocalModelWorker(endpoint="https://api.example.com/v1",
                         allow_remote=True)
        with self.assertRaises(ValueError):
            LocalModelWorker(endpoint="not a url")

    def test_run_via_mocked_transport(self):
        seen = {}

        def transport(url, payload, timeout, headers):
            seen.update(url=url, payload=payload, timeout=timeout,
                        headers=headers)
            return fake_reply(usage={"total_tokens": 250})

        worker = LocalModelWorker(model="llama3.1", timeout=7,
                                  transport=transport)
        task = make_task(constraints=("no secrets",))
        result = worker.run(task)
        self.assertEqual(seen["url"],
                         "http://localhost:11434/v1/chat/completions")
        self.assertEqual(seen["timeout"], 7)
        self.assertEqual(seen["payload"]["model"], "llama3.1")
        prompt = seen["payload"]["messages"][1]["content"]
        self.assertIn("Build in public", prompt)
        self.assertIn("no secrets", prompt)
        self.assertNotIn("Authorization", seen["headers"])
        self.assertEqual(result.output, "done: planned it")
        self.assertEqual(result.worker, "local-model")
        self.assertGreaterEqual(result.cost_credits, 1)
        self.assertLessEqual(result.cost_credits,
                             worker.estimate_cost(task))
        self.assertTrue(any("llama3.1@localhost" in e
                            for e in result.evidence))

    def test_api_key_only_in_header_never_in_result(self):
        seen = {}

        def transport(url, payload, timeout, headers):
            seen.update(headers=headers, payload=payload)
            return fake_reply()

        worker = LocalModelWorker(api_key="sekret", transport=transport)
        result = worker.run(make_task())
        self.assertEqual(seen["headers"]["Authorization"], "Bearer sekret")
        self.assertNotIn("sekret", json.dumps(result.to_dict()))
        self.assertNotIn("sekret", json.dumps(seen["payload"]))

    def test_graceful_failure_modes(self):
        def boom(url, payload, timeout, headers):
            raise WorkerError("local model endpoint unreachable: refused")

        with self.assertRaises(WorkerError):
            LocalModelWorker(transport=boom).run(make_task())
        for bad in ({}, {"choices": []},
                    {"choices": [{"message": {"content": "  "}}]}):
            worker = LocalModelWorker(
                transport=lambda *a, _bad=bad: _bad)
            with self.assertRaises(WorkerError):
                worker.run(make_task())

    def test_default_transport_uses_urllib_and_maps_errors(self):
        body = json.dumps(fake_reply()).encode()
        response = mock.MagicMock()
        response.read.return_value = body
        response.__enter__.return_value = response
        with mock.patch.object(workers._urlrequest, "urlopen",
                               return_value=response) as urlopen:
            result = LocalModelWorker().run(make_task())
            self.assertEqual(result.output, "done: planned it")
            request = urlopen.call_args[0][0]
            self.assertEqual(
                request.full_url,
                "http://localhost:11434/v1/chat/completions")
            self.assertEqual(urlopen.call_args[1]["timeout"], 60)
        with mock.patch.object(
                workers._urlrequest, "urlopen",
                side_effect=urllib.error.URLError("refused")):
            with self.assertRaises(WorkerError):
                LocalModelWorker().run(make_task())

    def test_worker_error_stops_run_without_spending(self):
        def boom(url, payload, timeout, headers):
            raise WorkerError("local model endpoint unreachable: refused")

        worker = LocalModelWorker(transport=boom)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "l.jsonl"
            result = Captain650(10000, p).run_goal_with_workers(
                "Build in public", budget_credits=100, worker=worker)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["stopped_reason"], "worker_error")
            self.assertEqual(result["completed_tasks"], 0)
            self.assertEqual(result["budget"]["spent_credits"], 0)
            events = [json.loads(line)["event"]
                      for line in p.read_text().splitlines() if line.strip()]
            self.assertIn("worker_error", events)
            self.assertTrue(verify(p)[0])

    def test_cli_local_worker_rejects_remote_endpoint(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["work", "--goal", "Build in public",
                         "--worker", "local",
                         "--endpoint", "https://api.example.com/v1",
                         "--ledger", "/tmp/never-written.jsonl"])
        self.assertEqual(code, 2)
        self.assertIn("non-loopback", err.getvalue())


if __name__ == "__main__":
    unittest.main()
