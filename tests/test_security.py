import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contracts import ContractError, read_document, validate_request
from migration_adapter import discover, run_plan
from rehearse import Sandbox, rehearse
from schema_api import run_request

ROOT = Path(__file__).resolve().parents[1]


class SecurityRegression(unittest.TestCase):
    def test_nonregular_file_and_symlink(self):
        if not hasattr(os, "O_NOFOLLOW"):
            self.skipTest("requires POSIX no-follow")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            regular = root / "regular.json"
            regular.write_text("{}")
            link = root / "link.json"
            link.symlink_to(regular)
            fifo = root / "pipe.json"
            os.mkfifo(fifo)
            for path in (link, fifo, root):
                with self.subTest(path=path), self.assertRaises(ContractError):
                    read_document(path)

    def test_json_depth_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            for raw in ("[" * 66 + "0" + "]" * 66, '{"x":1e999}', '{"x":NaN}'):
                path.write_text(raw)
                with self.assertRaises(ContractError):
                    read_document(path)

    def test_direct_engine_bounds(self):
        for kwargs in ({"rows": True}, {"rows": 10001}, {"worker_count": 0},
                       {"hold_ms": 3001}, {"lock_budget": -1}):
            with self.subTest(kwargs=kwargs), patch("rehearse.Sandbox") as sandbox:
                with self.assertRaises(ValueError):
                    rehearse("additive", 10000, **kwargs)
                sandbox.assert_not_called()

    def test_direct_plan_bounds(self):
        plan = discover(ROOT / "examples/migrations/pass")
        bad = [plan | {"migrations": []}, plan | {"migrations": plan["migrations"] * 9},
               plan | {"migrations": list(reversed(plan["migrations"]))},
               plan | {"fixture": plan["fixture"] | {"rows": 999999}}]
        for item in bad:
            with patch("migration_adapter.Sandbox") as sandbox:
                with self.assertRaises(ContractError):
                    run_plan(item)
                sandbox.assert_not_called()

    def test_seeded_invalid_request_mutations(self):
        rng = random.Random(1106)
        fixture = json.loads((ROOT / "examples/rehearsal.json").read_text())
        keys = ("rows", "workers", "hold_ms", "query_budget_ms", "lock_budget_ms")
        with patch("schema_api.rehearse") as live:
            for _ in range(500):
                key = rng.choice(keys)
                value = rng.choice([None, True, [], {}, -1, 99999999, "SQL", 1.5])
                report = run_request({"schema_version": 1, "mode": "rehearse",
                                      "input": fixture | {key: value}})
                self.assertEqual(report["status"], "error")
            live.assert_not_called()

    def test_cyclic_python_input(self):
        value = {}
        value["cycle"] = value
        with self.assertRaises(ContractError):
            validate_request(value)

    def test_checked_in_main_ruleset(self):
        ruleset = json.loads((ROOT / ".github/rulesets/main.json").read_text())
        self.assertEqual(ruleset["enforcement"], "active")
        self.assertEqual(ruleset["bypass_actors"], [])
        rules = {rule["type"]: rule for rule in ruleset["rules"]}
        self.assertTrue({"deletion", "non_fast_forward", "pull_request", "required_status_checks"} <= set(rules))
        required = rules["required_status_checks"]["parameters"]
        self.assertTrue(required["strict_required_status_checks_policy"])
        self.assertEqual({c["context"] for c in required["required_status_checks"]},
                         {"Local tests", "Dependency and secret checks"})

    def test_evidence_hash_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            original = b'{"status":"ok"}\n'
            path.write_bytes(original)
            expected = hashlib.sha256(original).hexdigest()
            command = [sys.executable, str(ROOT / "evidence_integrity.py"), str(path),
                       "--expect", expected]
            good = subprocess.run(command, capture_output=True, text=True, timeout=10)
            self.assertEqual(good.returncode, 0)
            self.assertEqual(json.loads(good.stdout)["status"], "match")
            path.write_bytes(original + b" ")
            bad = subprocess.run(command, capture_output=True, text=True, timeout=10)
            self.assertEqual(bad.returncode, 1)
            self.assertEqual(json.loads(bad.stdout)["status"], "mismatch")


@unittest.skipUnless(os.environ.get("SR_RUN_POSTGRES") == "1", "requires disposable PostgreSQL")
class LivePrivilegeTests(unittest.TestCase):
    def test_owner_and_reader_are_not_superusers(self):
        with Sandbox() as db:
            self.assertEqual(db.value("SELECT current_user;"), "sr_owner")
            db.value("CREATE TABLE privilege_test (id integer); INSERT INTO privilege_test VALUES (1);")
            for sql in ("SELECT id FROM privilege_test;", "SELECT current_user;"):
                self.assertEqual(db.query(sql, "sr-client").returncode, 0)
            self.assertEqual(db.query("SELECT current_user;", "sr-client").stdout.strip(), "sr_reader")
            for sql in ("DROP TABLE privilege_test;", "INSERT INTO privilege_test VALUES (2);",
                        "CREATE TABLE forbidden(id integer);", "CREATE TEMP TABLE forbidden(id integer);",
                        "CREATE ROLE forbidden;"):
                self.assertNotEqual(db.query(sql, "sr-client").returncode, 0)
            self.assertNotEqual(db.query("CREATE ROLE forbidden;").returncode, 0)
            self.assertEqual(db.value("SELECT count(*) FROM pg_roles WHERE rolname IN ('sr_owner','sr_reader') AND rolsuper;"), "0")
