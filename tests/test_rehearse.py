import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rehearse import Sandbox, findings_for, load_fixture, diagnostic_sqlstate
from runtime_image import resolve_runtime

ROOT = Path(__file__).resolve().parents[1]


class FindingsTests(unittest.TestCase):
    def report(self):
        baseline = {"columns": ["id", "payload"], "row_count": 100,
                    "id_digest": "id", "payload_digest": "payload"}
        return {"before": baseline, "after": dict(baseline),
                "migration": {"outcome": "committed"},
                "clients": {"old": True, "new": True},
                "workload": {"errors": 0, "max_query_ms": 200, "lock_wait_samples": 2}}

    def test_redacted_sqlstate(self):
        result = subprocess.CompletedProcess([], 1, "", "ERROR:  23514: synthetic private detail")
        self.assertEqual(diagnostic_sqlstate(result), "23514")
        result = subprocess.CompletedProcess([], 1, "", "private detail")
        self.assertEqual(diagnostic_sqlstate(result), "unknown")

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

    @patch("rehearse.resolve_runtime", return_value="sha256:" + "a" * 64)
    @patch("rehearse.run")
    def test_sandbox_isolation_and_cleanup(self, run, resolve):
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        with Sandbox() as db:
            args = run.call_args_list[0].args[0]
            self.assertIn("--network", args)
            self.assertEqual(args[args.index("--network") + 1], "none")
            self.assertIn("--pull=never", args)
            self.assertIn("no-new-privileges", args)
            self.assertIn("--memory-swap", args)
            self.assertIn("ALL", args)
            self.assertIn("70:70", args)
            self.assertIn("--tmpfs", args)
            self.assertEqual(args[-1], resolve.return_value)
            self.assertNotIn("--publish", args)
            self.assertNotIn("--volume", args)
            self.assertNotIn("--privileged", args)
            self.assertTrue(db.name.startswith("schema-rehearsal-"))
        self.assertEqual(run.call_args.args[0], ["docker", "rm", "-f", "-v", db.name])

    @patch("rehearse.resolve_runtime", return_value="sha256:" + "a" * 64)
    @patch("rehearse.run")
    def test_cleanup_after_startup_failure(self, run, resolve):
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
        self.assertEqual(report["image"], resolve_runtime())
        lock = report["lock"]
        self.assertIsNotNone(lock["hold_lower_ms"])
        self.assertIsNotNone(lock["wait_lower_ms"])
        self.assertLessEqual(lock["hold_lower_ms"], lock["hold_upper_ms"])
        self.assertLessEqual(lock["wait_lower_ms"], lock["wait_upper_ms"])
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

    def test_index(self):
        report = self.scenario("index", 0)
        self.assertTrue(any("items_payload_idx" in i for i in report["after"]["indexes"]))
        self.assertEqual(report["before"]["details_digest"], report["after"]["details_digest"])

    def test_foreign_key(self):
        report = self.scenario("foreign-key", 0)
        self.assertTrue(any("details_item_fk:" in c for c in report["after"]["constraints"]))

    def test_constraint(self):
        report = self.scenario("constraint", 0)
        self.assertTrue(any("payload_nonempty:" in c for c in report["after"]["constraints"]))

    def test_data_change(self):
        report = self.scenario("data-change", 1)
        self.assertIn({"code": "data_preservation_changed", "field": "details_digest"},
                      report["findings"])

    def test_configured_concurrency_and_lock_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "fixture.json"
            fixture.write_text(json.dumps({"scenario": "additive", "rows": 250,
                                          "workers": 3, "hold_ms": 2000,
                                          "query_budget_ms": 10000, "lock_budget_ms": 0}))
            proc = subprocess.run([sys.executable, str(ROOT / "rehearse.py"),
                                   "--fixture", str(fixture)], capture_output=True,
                                  text=True, timeout=150)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["before"]["row_count"], 250)
        self.assertEqual(report["after"]["details_count"], 250)
        self.assertEqual(report["fixture"]["workers"], 3)
        self.assertEqual(report["workload"]["baseline_workers"], 3)
        self.assertIn("lock_hold_budget_exceeded", {f["code"] for f in report["findings"]})


class FixtureTests(unittest.TestCase):
    def test_valid_and_invalid_fixtures(self):
        data = {"scenario": "additive", "rows": 250, "workers": 3,
                "hold_ms": 2000, "query_budget_ms": 10000, "lock_budget_ms": 5000}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            path.write_text(json.dumps(data))
            self.assertEqual(load_fixture(path), data)
            for changes in ({"rows": True}, {"rows": 10001}, {"workers": 0},
                            {"hold_ms": 3001}, {"scenario": "DROP TABLE"},
                            {"sql": "SELECT 1"}, {"lock_budget_ms": -1}):
                with self.subTest(changes=changes):
                    path.write_text(json.dumps(data | changes))
                    with self.assertRaises(ValueError):
                        load_fixture(path)
            for raw in ('{"rows":1,"rows":2}', "[]", " " * 8193):
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    load_fixture(path)

    def test_invalid_fixture_does_not_start_docker(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text('{"scenario":"unsupported"}')
            proc = subprocess.run([sys.executable, str(ROOT / "rehearse.py"),
                                   "--fixture", str(path)], capture_output=True,
                                  text=True, timeout=5)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["status"], "execution_error")
