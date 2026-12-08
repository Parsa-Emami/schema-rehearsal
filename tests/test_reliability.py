import json
import os
import subprocess
import unittest
from unittest.mock import Mock, patch
from rehearse import Sandbox, rehearse, seed_sql, rehearse_in_sandbox
from schema_api import run_request
from contracts import upgrade_legacy


def completed(code=0, stdout=""):
    return subprocess.CompletedProcess([], code, stdout, "")


class CleanupFaultTests(unittest.TestCase):
    def sandbox(self):
        db = Sandbox()
        db.created = True
        return db

    def test_remove_timeout_but_container_absent(self):
        db = self.sandbox()
        with patch("rehearse.run", side_effect=[subprocess.TimeoutExpired("docker", 15), completed()]) as run:
            db.__exit__(None, None, None)
        self.assertFalse(db.created)
        self.assertIn("name=^/" + db.name + "$", run.call_args.args[0])

    def test_remove_retries_only_owned_name(self):
        db = self.sandbox()
        with patch("rehearse.run", side_effect=[completed(1), completed(0, db.name), completed()]) as run:
            db.__exit__(None, None, None)
        self.assertEqual(run.call_args_list[0].args[0], run.call_args_list[2].args[0])
        self.assertFalse(db.created)

    def test_unconfirmed_cleanup_preserves_state(self):
        db = self.sandbox()
        with patch("rehearse.run", side_effect=[completed(1), completed(1), OSError(), completed(1)]):
            with self.assertRaisesRegex(RuntimeError, "cleanup could not be confirmed"):
                db.__exit__(None, None, None)
        self.assertTrue(db.created)
        with patch("rehearse.run", return_value=completed()):
            db.__exit__(None, None, None)
        self.assertFalse(db.created)

    def test_partial_worker_start_stops_and_joins_only_started_thread(self):
        db = Mock()
        db.value.side_effect = [json.dumps({"columns": ["id", "payload"]}), "16"]
        started = Mock()
        started.is_alive.return_value = False
        failed = Mock()
        failed.start.side_effect = RuntimeError("thread startup failed")
        with patch("rehearse.threading.Thread", side_effect=[started, failed]):
            with self.assertRaisesRegex(RuntimeError, "thread startup failed"):
                rehearse_in_sandbox(db, "additive", 10000, 100, 1, 2000, 10000)
        started.join.assert_called_once()
        failed.join.assert_not_called()
        db.query.assert_not_called()

    def test_unavailable_runtime_does_not_start_container(self):
        with patch("rehearse.resolve_runtime", side_effect=RuntimeError("unavailable")), patch("rehearse.run") as run:
            with self.assertRaises(RuntimeError):
                with Sandbox():
                    self.fail("unexpected sandbox")
            run.assert_not_called()

    def test_api_does_not_claim_success_after_cleanup_failure(self):
        request = upgrade_legacy({"scenario": "additive", "rows": 100, "workers": 1,
                                  "hold_ms": 2000, "query_budget_ms": 10000,
                                  "lock_budget_ms": 10000}, "rehearse")
        with patch("schema_api.rehearse", side_effect=RuntimeError("sandbox cleanup could not be confirmed")):
            self.assertEqual(run_request(request)["error"], {"code": "execution_failed"})


@unittest.skipUnless(os.environ.get("SR_RUN_POSTGRES") == "1", "requires prepared local runtime")
class LiveFaultTests(unittest.TestCase):
    def test_owned_container_killed_then_fresh_recovery(self):
        db = Sandbox()
        with db:
            db.value(seed_sql(100))
            killed = subprocess.run(["docker", "kill", db.name], capture_output=True, text=True, timeout=15)
            self.assertEqual(killed.returncode, 0)
            with self.assertRaises(RuntimeError):
                db.value("SELECT count(*) FROM items;")
        self.assertFalse(db.created)
        listed = subprocess.run(["docker", "ps", "-a", "--filter", "name=^/" + db.name + "$",
                                 "--format", "{{.Names}}"], capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(listed.stdout.strip(), "")
        report = rehearse("additive", 10000)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["before"]["row_count"], 100)
