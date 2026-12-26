import json
from pathlib import Path
import subprocess
import sys
import unittest

from workflow import BUILTINS, ValidationError, run

class WorkflowTests(unittest.TestCase):
    def test_example_is_reordered_and_deterministic(self):
        spec = json.loads(Path("example.json").read_text())
        report = run(spec)
        self.assertEqual(report, run(spec))
        self.assertEqual(report["execution_order"], ["plan", "analyze", "review"])
        self.assertEqual(report["tasks"][0]["output"]["step_count"], 3)
        self.assertEqual(report["tasks"][1]["output"]["word_count"], 7)
        self.assertTrue(report["tasks"][2]["output"]["accepted"])

    def test_real_cli(self):
        result = subprocess.run([sys.executable, "workflow.py", "example.json"], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["status"], "succeeded")

    def test_failure_skips_dependents_but_other_work_runs(self):
        def fail(text, deps):
            raise RuntimeError("private diagnostic")
        workers = {**BUILTINS, "fail": fail}
        report = run({"tasks": [
            {"id": "a", "role": "fail", "retries": 2},
            {"id": "blocked", "role": "review", "depends_on": ["a"]},
            {"id": "independent", "role": "plan", "text": "Finish"}
        ]}, workers)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(len(report["tasks"][0]["attempts"]), 3)
        self.assertEqual(report["tasks"][1]["status"], "skipped")
        self.assertEqual(report["tasks"][1]["blocked_by"], ["a"])
        self.assertEqual(report["tasks"][2]["status"], "succeeded")
        self.assertNotIn("private diagnostic", json.dumps(report))

    def test_retry_succeeds(self):
        calls = []
        def flaky(text, deps):
            calls.append(text)
            if len(calls) == 1:
                raise RuntimeError()
            return {"done": True}
        report = run({"tasks": [{"id": "a", "role": "flaky", "retries": 1}]}, {"flaky": flaky})
        self.assertEqual([a["status"] for a in report["tasks"][0]["attempts"]], ["failed", "succeeded"])

    def test_invalid_graphs_are_rejected_before_any_execution(self):
        cases = [
            [{"id": "a", "role": "plan"}, {"id": "a", "role": "plan"}],
            [{"id": "a", "role": "plan", "depends_on": ["missing"]}],
            [{"id": "a", "role": "plan", "depends_on": ["a"]}],
            [{"id": "a", "role": "plan", "depends_on": ["b"]}, {"id": "b", "role": "review", "depends_on": ["a"]}],
            [{"id": "a", "role": "shell"}],
            [{"id": "a", "role": "plan", "retries": True}],
            [{"id": "a", "role": "plan", "command": "echo hi"}]
        ]
        for tasks in cases:
            with self.subTest(tasks=tasks), self.assertRaises(ValidationError):
                run({"tasks": tasks})

    def test_worker_cannot_mutate_prior_evidence(self):
        def mutate(text, deps):
            deps["a"]["steps"].clear()
            return {"mutated_copy": True}
        report = run({"tasks": [{"id": "a", "role": "plan", "text": "A"}, {"id": "b", "role": "mutate", "depends_on": ["a"]}]}, {**BUILTINS, "mutate": mutate})
        self.assertEqual(report["tasks"][0]["output"]["steps"], ["A"])

    def test_validation_prevents_worker_side_effects(self):
        calls = []
        def worker(*args):
            calls.append(1)
            return {}
        with self.assertRaises(ValidationError):
            run({"tasks": [{"id": "valid", "role": "worker"}, {"id": "bad", "role": "worker", "depends_on": ["missing"]}]}, {"worker": worker})
        self.assertEqual(calls, [])

    def test_review_reports_negative_content_assessment(self):
        report = run({"tasks": [
            {"id": "empty", "role": "plan"},
            {"id": "review", "role": "review", "depends_on": ["empty"]}
        ]})
        self.assertEqual(report["status"], "succeeded")
        self.assertFalse(report["tasks"][1]["output"]["accepted"])

    def test_invalid_worker_output_rejected(self):
        report = run({"tasks": [{"id": "a", "role": "bad"}]}, {"bad": lambda *args: {"number": float("nan")}})
        self.assertEqual(report["status"], "failed")

if __name__ == "__main__":
    unittest.main()
