import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from contracts import ContractError, matches, schema, upgrade_legacy, validate_report, validate_request
from schema_api import exit_code, run_request

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


def cli(*args):
    return subprocess.run([sys.executable, str(ROOT / "schema_rehearsal.py"), *map(str, args)],
                          capture_output=True, text=True, timeout=150)


class ContractTests(unittest.TestCase):
    def test_legacy_offline_semantics(self):
        for name, expected in (("pass.json", 0), ("finding.json", 1)):
            with self.subTest(name=name):
                document = upgrade_legacy(example(name), "check")
                report = run_request(document)
                legacy = subprocess.run([sys.executable, str(ROOT / "check.py"),
                                         str(ROOT / "examples" / name)],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(exit_code(report), expected)
                self.assertEqual(report["findings"], json.loads(legacy.stdout)["findings"])
                self.assertEqual(validate_report(report), report)

    def test_version_and_invalid_requests(self):
        base = upgrade_legacy(example("rehearsal.json"), "rehearse")
        for changes, expected in (({"schema_version": 2}, "unsupported_version"),
                                  ({"schema_version": True}, "unsupported_version"),
                                  ({"mode": "other"}, "invalid_request"),
                                  ({"extra": 1}, "invalid_request")):
            with self.subTest(changes=changes), patch("schema_api.rehearse") as live:
                report = run_request(base | changes)
                self.assertEqual(report["error"]["code"], expected)
                live.assert_not_called()
        for changes in ({"rows": True}, {"rows": 0}, {"workers": 5}, {"sql": "SELECT 1"}):
            with self.subTest(changes=changes), patch("schema_api.rehearse") as live:
                report = run_request(base | {"input": base["input"] | changes})
                self.assertEqual(report["error"]["code"], "invalid_request")
                live.assert_not_called()

    def test_offline_types_and_identifiers(self):
        base = upgrade_legacy(example("pass.json"), "check")
        for changes in ({"before": {"orders": "status"}},
                        {"before": {"orders": ["id", "id"]}},
                        {"before": {"": ["id"]}},
                        {"after": {"x" * 257: ["id"]}},
                        {"lock_ms": True}, {"lock_ms": -1}):
            with self.subTest(changes=changes):
                self.assertEqual(run_request(base | {"input": base["input"] | changes})["error"]["code"],
                                 "invalid_request")

    def test_execution_failure_is_redacted(self):
        request = upgrade_legacy(example("rehearsal.json"), "rehearse")
        with patch("schema_api.rehearse", side_effect=RuntimeError("sensitive internal detail")):
            report = run_request(request)
        self.assertEqual(report["error"], {"code": "execution_failed"})
        self.assertNotIn("sensitive", json.dumps(report))

    def test_reports_reject_invalid_shape(self):
        report = run_request(upgrade_legacy(example("pass.json"), "check"))
        for changes in ({"status": "findings"}, {"error": {"code": "input_io"}},
                        {"schema_version": 2}, {"extra": True}):
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                validate_report(report | changes)

    def test_unsupported_schema_keyword_fails_closed(self):
        with self.assertRaises(RuntimeError):
            matches("x", {"format": "uri"})

    def test_legacy_fixture_upgrade_preserves_data(self):
        for name, mode in (("pass.json", "check"), ("rehearsal.json", "rehearse")):
            data = example(name)
            self.assertEqual(upgrade_legacy(data, mode)["input"], data)
            with self.assertRaises(ContractError):
                upgrade_legacy(upgrade_legacy(data, mode), mode)


class UnifiedCliTests(unittest.TestCase):
    def test_upgrade_validate_run_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            request = Path(directory) / "request.json"
            evidence = Path(directory) / "report.json"
            upgraded = cli("upgrade", ROOT / "examples/finding.json", "--mode", "check",
                           "--output", request)
            self.assertEqual(upgraded.returncode, 0, upgraded.stderr)
            self.assertEqual(json.loads(upgraded.stdout), json.loads(request.read_text()))
            valid = cli("validate", request)
            self.assertEqual(valid.returncode, 0)
            result = cli("run", request, "--output", evidence)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(validate_report(json.loads(result.stdout)), json.loads(evidence.read_text()))
            original = evidence.read_bytes()
            repeated = cli("run", request, "--output", evidence)
            self.assertEqual(repeated.returncode, 2)
            self.assertEqual(json.loads(repeated.stdout)["error"]["code"], "export_failed")
            self.assertEqual(evidence.read_bytes(), original)
            self.assertEqual(sorted(p.name for p in Path(directory).iterdir()),
                             ["report.json", "request.json"])

    def test_invalid_input_and_usage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "request.json"
            for raw, expected in ((b'{"a":1,"a":2}', "duplicate_key"),
                                  (b'{"a":NaN}', "invalid_json"),
                                  (b'\xff', "invalid_json"),
                                  (b' ' * (2 * 1024 * 1024 + 1), "input_too_large")):
                path.write_bytes(raw)
                result = cli("run", path)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(json.loads(result.stdout)["error"]["code"], expected)
            result = cli("run", Path(directory) / "missing")
            self.assertEqual(json.loads(result.stdout)["error"]["code"], "input_io")
        result = cli("unknown")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"]["code"], "invalid_arguments")

    def test_schema_output(self):
        for kind in ("request", "report"):
            result = cli("schema", kind)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout), schema(kind))


@unittest.skipUnless(os.environ.get("SR_RUN_POSTGRES") == "1", "requires disposable PostgreSQL")
class LiveContractTests(unittest.TestCase):
    def test_live_report_contract(self):
        data = example("rehearsal.json")
        data["workers"] = 1
        data["hold_ms"] = 2000
        report = run_request(upgrade_legacy(data, "rehearse"))
        self.assertEqual(report["status"], "ok", report)
        self.assertEqual(report["evidence"]["before"]["row_count"], data["rows"])
        self.assertEqual(report["evidence"]["migration"]["outcome"], "committed")
        self.assertEqual(validate_report(report), report)
