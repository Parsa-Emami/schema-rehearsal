import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark_suite import (compare, distribution, fixture, offline_case,
                             cgroup_metrics, collect, live_case)
from contracts import ContractError

ROOT = Path(__file__).resolve().parents[1]


class StatisticsTests(unittest.TestCase):
    def test_distribution(self):
        result = distribution(list(range(1, 101)))
        self.assertEqual(result["n"], 100)
        self.assertEqual(result["p50"], 50.5)
        self.assertEqual(result["p95"], 95)
        self.assertEqual(result["p99"], 99)
        self.assertEqual(result["max"], 100)
        self.assertIsNone(distribution([]))
        for invalid in ([float("nan")], [-1], [True], [float("inf")]):
            with self.assertRaises(ValueError):
                distribution(invalid)

    def test_fixture_deterministic_and_correct(self):
        self.assertEqual(fixture(40, 16), fixture(40, 16))
        case = offline_case(2, 8, 3)
        self.assertEqual(case["expected_findings"], 5)
        self.assertEqual(case["core"]["wall_ms"]["n"], 3)
        self.assertEqual(case["api"]["wall_ms"]["n"], 3)
        self.assertGreater(case["core"]["operations_per_second"], 0)

    def test_cgroup_unavailable_is_not_zero(self):
        with patch("benchmark_suite.subprocess.run", side_effect=OSError):
            self.assertEqual(cgroup_metrics(type("DB", (), {"name": "sandbox"})()),
                             {"container_cpu_ms": None, "container_memory_peak_bytes": None})

    def test_cgroup_counters(self):
        result = subprocess.CompletedProcess([], 0, "usage_usec 1234000\nuser_usec 900000\n4096\n", "")
        with patch("benchmark_suite.subprocess.run", return_value=result):
            self.assertEqual(cgroup_metrics(type("DB", (), {"name": "sandbox"})()),
                             {"container_cpu_ms": 1234.0, "container_memory_peak_bytes": 4096})

    def test_live_aggregation(self):
        trial = {"startup_ms": 10, "seed_ms": 5, "rehearsal_ms": 30, "cleanup_ms": 5,
                 "total_ms": 50, "migration_ms": 20, "container_cpu_ms": None,
                 "container_memory_peak_bytes": None, "query_latency_ms": [2, 4],
                 "query_invocations": 2, "workload_seconds": 0.5, "image": "sha256:" + "a" * 64}
        with patch("benchmark_suite.live_trial", return_value=trial):
            case = live_case("additive", 100, 1, 3)
        self.assertEqual(case["metrics"]["query_latency_ms"]["n"], 6)
        self.assertEqual(case["metrics"]["query_invocations_per_second"], 4)
        self.assertIsNone(case["metrics"]["container_cpu_ms"])


class RegressionTests(unittest.TestCase):
    def baseline(self):
        metric = {"wall_ms": {"p50": 1, "p95": 2}}
        return {"benchmark_version": 1, "smoke": False, "mode": "offline",
                "machine": {"arch": "test"}, "source": {"commit": "test", "dirty": False}, "cases": [{"id": "offline-test",
                "configuration": {"iterations": 30}, "core": copy.deepcopy(metric),
                "api": copy.deepcopy(metric)}]}

    def test_regression_and_noise(self):
        baseline = self.baseline()
        current = copy.deepcopy(baseline)
        current["cases"][0]["api"]["wall_ms"]["p95"] = 3
        result = compare(baseline, current, 25)
        self.assertEqual(result["status"], "regression")
        self.assertEqual(result["findings"][0]["metric"], "api_wall_p95")
        current["cases"][0]["api"]["wall_ms"]["p95"] = 2.05
        self.assertEqual(compare(baseline, current, 25)["status"], "ok")

    def test_reject_incomparable_runs(self):
        baseline = self.baseline()
        for change in ({"smoke": True}, {"machine": {"arch": "different"}},
                       {"cases": []}, {"benchmark_version": 2}, {"source": {"dirty": True}}):
            with self.assertRaises(ContractError):
                compare(baseline, baseline | change, 25)
        current = copy.deepcopy(baseline)
        current["cases"][0]["configuration"]["iterations"] = 40
        with self.assertRaises(ContractError):
            compare(baseline, current, 25)

    def test_cli_smoke_and_sample_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            cmd = [sys.executable, str(ROOT / "benchmark_suite.py"), "run",
                   "--mode", "offline", "--iterations", "2"]
            bad = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(json.loads(bad.stdout)["error"], "insufficient_samples")
            good = subprocess.run(cmd + ["--smoke", "--output", str(output)],
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            report = json.loads(output.read_text())
            self.assertEqual(len(report["cases"]), 3)
            self.assertTrue(report["smoke"])
            self.assertEqual(report, json.loads(good.stdout))
