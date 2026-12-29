import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from contracts import validate_report, upgrade_legacy
from schema_api import run_request, exit_code

ROOT = Path(__file__).resolve().parents[1]
BASELINE = json.loads((ROOT / "tests/fixtures/r16-contract-baseline.json").read_text(encoding="utf-8"))


class StableContractTests(unittest.TestCase):
    def test_frozen_schema_bytes(self):
        for name, expected in BASELINE["schema_git_blob_ids"].items():
            data = (ROOT / "schemas" / name).read_text(encoding="utf-8").encode("utf-8")
            # Git blob ID is a change detector, not an authenticity assertion.
            actual = hashlib.sha1(("blob " + str(len(data)) + "\0").encode("ascii") + data, usedforsecurity=False).hexdigest()
            self.assertEqual(actual, expected, "v1 schema changed; require explicit compatibility review")

    def test_golden_offline_api_and_cli(self):
        for item in BASELINE["offline_cases"]:
            raw = ROOT / "examples" / item["fixture"]
            request = upgrade_legacy(json.loads(raw.read_text(encoding="utf-8")), "check")
            report = run_request(request)
            self.assertEqual(report, item["report"])
            self.assertEqual(exit_code(report), item["exit"])
            self.assert_cli_matches(request, report, item["exit"])

    def assert_cli_matches(self, request, report, expected_exit):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "request.json"
            path.write_text(json.dumps(request), encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "schema_rehearsal.py"), "run", str(path)],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, expected_exit, result.stderr)
            self.assertEqual(json.loads(result.stdout), report)

    def test_offline_lock_limit_is_inclusive_in_api_and_cli(self):
        request = json.loads((ROOT / "examples/request-v1.json").read_text(encoding="utf-8"))
        request["input"]["lock_budget_ms"] = 200
        for ms, status, codes, rc in ((200, "ok", [], 0),
                                      (201, "findings", ["lock_budget_exceeded"], 1)):
            with self.subTest(ms=ms):
                request["input"]["lock_ms"] = ms
                report = run_request(request)
                self.assertEqual(report["status"], status)
                self.assertEqual([f["code"] for f in report["findings"]], codes)
                self.assertEqual(exit_code(report), rc)
                self.assert_cli_matches(request, report, rc)

    def test_removed_table_keeps_column_and_old_client_findings_in_order(self):
        expected = [
            {"code": "column_removed", "table": "orders", "column": "id"},
            {"code": "column_removed", "table": "orders", "column": "status"},
            {"code": "old_client_column_missing", "table": "orders", "column": "status"},
        ]
        for columns in (["status", "id"], ["id", "status"]):
            with self.subTest(columns=columns):
                data = {
                    "before": {"retained": ["id"], "orders": columns},
                    "after": {"retained": ["id"]},
                    "required_by_old_client": {"orders": ["status"], "retained": ["id"]},
                    "lock_ms": 200,
                    "lock_budget_ms": 200,
                }
                request = upgrade_legacy(data, "check")
                report = run_request(request)
                self.assertEqual(report["status"], "findings")
                self.assertEqual(report["findings"], expected)
                self.assertEqual(exit_code(report), 1)
                self.assert_cli_matches(request, report, 1)

                # Keeping the same table and columns must not report either removal.
                data["after"]["orders"] = columns
                request = upgrade_legacy(data, "check")
                report = run_request(request)
                self.assertEqual(report["status"], "ok")
                self.assertEqual(report["findings"], [])
                self.assertEqual(exit_code(report), 0)
                self.assert_cli_matches(request, report, 0)

    def test_prior_registry_and_current_local_image_reports(self):
        report = BASELINE["illustrative_live_report"]
        self.assertEqual(validate_report(report), report)
        changed = report | {"evidence": report["evidence"] | {"image": "sha256:" + "1" * 64}}
        self.assertEqual(validate_report(changed), changed)
        for image in ("postgres:latest", "sha256:short", "sha256:" + "G" * 64):
            with self.assertRaises(RuntimeError):
                validate_report(report | {"evidence": report["evidence"] | {"image": image}})
