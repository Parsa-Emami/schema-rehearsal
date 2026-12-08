import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contracts import ContractError, validate_report
from migration_adapter import discover, main, MAX_BYTES, MAX_FILES

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples" / "migrations"
ADD = "ALTER TABLE items ADD COLUMN note text;\n"


class DiscoveryTests(unittest.TestCase):
    def test_numeric_order_and_raw_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("V10__note.sql", "V2__note.sql", "V01__note.sql"):
                (directory / name).write_text(ADD, encoding="utf-8")
            plan = discover(directory)
            self.assertEqual([m["version"] for m in plan["migrations"]], [1, 2, 10])
            self.assertEqual(plan["migrations"][0]["sha256"], hashlib.sha256(ADD.encode()).hexdigest())
            self.assertEqual(plan, discover(directory))

    def test_reject_unsupported_input(self):
        cases = [
            {"V1__a.sql": ADD, "V01__b.sql": ADD},
            {"V0__zero.sql": ADD},
            {"R__repeat.sql": ADD},
            {"V1.1__decimal.sql": ADD},
            {"V1__a.sql": ADD + "SELECT 2;"},
            {"V1__a.sql": " " * (MAX_BYTES + 1)},
            {f"V{i}__a.sql": ADD for i in range(1, MAX_FILES + 2)},
            {},
        ]
        for case in cases:
            with self.subTest(names=list(case)), tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                for name, value in case.items():
                    (directory / name).write_text(value, encoding="utf-8")
                with self.assertRaises(ContractError):
                    discover(directory)

    def test_symlink_and_nonregular_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "external.sql"
            target.write_text(ADD)
            directory = root / "migrations"
            directory.mkdir()
            path = directory / "V1__a.sql"
            path.symlink_to(target)
            with self.assertRaises(OSError):
                discover(directory)
            path.unlink()
            os.mkfifo(path)
            with self.assertRaises(ContractError):
                discover(directory)

    def test_plan_drift_blocks_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "migrations"
            directory.mkdir()
            sql = directory / "V1__a.sql"
            sql.write_text(ADD)
            plan = Path(tmp) / "plan.json"
            self.assertEqual(main(["plan", str(directory), "--output", str(plan)]), 0)
            sql.write_text(ADD + "\n")
            with patch("migration_adapter.run_plan") as execute:
                self.assertEqual(main(["run", str(directory), "--expect", str(plan)]), 2)
                execute.assert_not_called()


@unittest.skipUnless(os.environ.get("SR_RUN_POSTGRES") == "1", "requires PostgreSQL sandbox")
class AdapterAcceptance(unittest.TestCase):
    def scenario(self, name, expected):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan.json"
            report = Path(tmp) / "report.json"
            command = [sys.executable, str(ROOT / "migration_adapter.py")]
            subprocess.run(command + ["plan", str(FIXTURES / name), "--output", str(plan)],
                           check=True, capture_output=True, timeout=10)
            proc = subprocess.run(command + ["run", str(FIXTURES / name), "--expect", str(plan),
                                             "--output", str(report)],
                                  capture_output=True, text=True, timeout=150)
            self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
            document = json.loads(report.read_text())
            self.assertEqual(document, json.loads(proc.stdout))
            for step in document["steps"]:
                validate_report(step["report"])
            return document

    def test_cumulative_pass(self):
        report = self.scenario("pass", 0)
        first, second = [step["report"]["evidence"] for step in report["steps"]]
        self.assertEqual(first["after"], second["before"])
        self.assertIn("note", second["after"]["columns"])
        self.assertTrue(any("items_payload_idx" in i for i in second["after"]["indexes"]))

    def test_findings_stop_following_steps(self):
        report = self.scenario("finding", 1)
        self.assertEqual(report["status"], "findings")
        self.assertEqual(len(report["plan"]["migrations"]), 2)
        self.assertEqual(len(report["steps"]), 1)

    def test_rollback_preserves_prior_migration(self):
        report = self.scenario("rollback", 1)
        first, second = [step["report"]["evidence"] for step in report["steps"]]
        self.assertEqual(second["migration"]["outcome"], "rolled_back")
        self.assertEqual(first["after"], second["before"])
        self.assertEqual(second["before"], second["after"])
        self.assertTrue(any("items_payload_idx" in i for i in second["after"]["indexes"]))
