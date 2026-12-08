import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from rehearse import Sandbox, findings_for

ROOT = Path(__file__).resolve().parents[1]


class FindingsTests(unittest.TestCase):
    def report(self):
        baseline = {"columns": ["id", "payload"], "row_count": 100,
                    "id_digest": "id", "payload_digest": "payload"}
        return {"before": baseline, "after": dict(baseline),
                "migration": {"outcome": "committed"},
                "clients": {"old": True, "new": True},
                "workload": {"errors": 0, "max_query_ms": 200, "lock_wait_samples": 2}}

    def test_clean(self):
        self.assertEqual(findings_for(self.report(), 200), [])

    def test_destructive_and_budget_findings(self):
        report = self.report()
        report["after"].update(columns=["id"], payload_digest=None)
        report["clients"]["old"] = False
        report["workload"]["errors"] = 1
        self.assertEqual({f["code"] for f in findings_for(report, 199)},
                         {"column_removed", "data_preservation_changed",
                          "client_incompatible", "workload_query_failed",
                          "query_latency_budget_exceeded"})

    def test_rollback_and_unobserved_lock(self):
        report = self.report()
        report["migration"]["outcome"] = "rolled_back"
        report["workload"]["lock_wait_samples"] = 0
        self.assertEqual({f["code"] for f in findings_for(report, 500)},
                         {"migration_failed", "lock_contention_not_observed"})

    @patch("rehearse.run")
    def test_sandbox_isolation_and_cleanup(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        with Sandbox() as db:
            args = run.call_args_list[0].args[0]
            self.assertIn("--network", args)
            self.assertEqual(args[args.index("--network") + 1], "none")
            self.assertIn("--pull=never", args)
            self.assertNotIn("--publish", args)
            self.assertNotIn("--volume", args)
            self.assertNotIn("--privileged", args)
            self.assertTrue(db.name.startswith("schema-rehearsal-"))
        self.assertEqual(run.call_args.args[0], ["docker", "rm", "-f", "-v", db.name])

    @patch("rehearse.run")
    def test_cleanup_after_startup_failure(self, run):
        run.side_effect = [subprocess.CompletedProcess([], 1, "", ""),
                           subprocess.CompletedProcess([], 0, "", "")]
        with self.assertRaises(RuntimeError):
            with Sandbox():
                self.fail("sandbox unexpectedly started")
        self.assertEqual(run.call_args.args[0][:4], ["docker", "rm", "-f", "-v"])


@unittest.skipUnless(os.environ.get("SR_RUN_POSTGRES") == "1",
                     "opt in with SR_RUN_POSTGRES=1 and a local Docker image")
class PostgreSQLAcceptanceTests(unittest.TestCase):
    def scenario(self, name, expected_exit):
        proc = subprocess.run([sys.executable, str(ROOT / "rehearse.py"), name,
                               "--query-budget-ms", "10000"],
                              capture_output=True, text=True, timeout=150)
        self.assertEqual(proc.returncode, expected_exit, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertGreater(report["workload"]["queries"], 0)
        self.assertGreater(report["workload"]["lock_wait_samples"], 0)
        self.assertEqual(report["before"]["row_count"], 100)
        return report

    def test_additive(self):
        report = self.scenario("additive", 0)
        self.assertEqual(report["migration"]["outcome"], "committed")
        self.assertEqual(report["clients"], {"old": True, "new": True})
        self.assertEqual(report["before"]["payload_digest"], report["after"]["payload_digest"])
        self.assertIn("note", report["after"]["columns"])

    def test_destructive(self):
        report = self.scenario("destructive", 1)
        self.assertFalse(report["clients"]["old"])
        self.assertTrue(report["clients"]["new"])
        self.assertIn("column_removed", {f["code"] for f in report["findings"]})
        self.assertIsNone(report["after"]["payload_digest"])

    def test_rollback(self):
        report = self.scenario("rollback", 1)
        self.assertEqual(report["migration"]["outcome"], "rolled_back")
        self.assertEqual(report["before"], report["after"])
        self.assertTrue(report["clients"]["old"])
        self.assertFalse(report["clients"]["new"])
