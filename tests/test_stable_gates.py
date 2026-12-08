import copy
import json
import runpy
import unittest
from pathlib import Path
from benchmark_suite import OFFLINE_CASES, LIVE_CASES

ROOT = Path(__file__).resolve().parents[1]
PERF = runpy.run_path(str(ROOT / "scripts/check_performance.py"))
STABLE = runpy.run_path(str(ROOT / "scripts/check_stable_readiness.py"))
COMMIT = "a" * 40
IMAGE = "sha256:" + "b" * 64


def stats(n, value=10):
    return {"n": n, "min": value, "p50": value, "p95": value, "p99": value, "max": value}


def corpus():
    cases = [{"id": f"offline-{t}x{c}", "configuration": {"tables": t, "columns": c, "iterations": 20},
              "core": {"wall_ms": stats(20)}, "api": {"wall_ms": stats(20)}}
             for t, c in OFFLINE_CASES]
    cases.extend({"id": f"live-{s}-{r}-{w}", "configuration": {"scenario": s, "rows": r, "workers": w,
                   "image": IMAGE, "repetitions": 3}, "trials": [{"image": IMAGE}] * 3,
                  "metrics": {"total_ms": stats(3), "query_latency_ms": stats(6)}}
                 for s, r, w in LIVE_CASES)
    return {"benchmark_version": 1, "mode": "all", "smoke": False,
            "source": {"commit": COMMIT, "dirty": False}, "cases": cases}


class PerformanceGateTests(unittest.TestCase):
    def test_complete_and_regression(self):
        report = corpus()
        self.assertEqual(PERF["assess"](report, COMMIT, IMAGE)["status"], "ok")
        report["cases"][0]["api"]["wall_ms"] = stats(20, 501)
        self.assertEqual(PERF["assess"](report, COMMIT, IMAGE)["status"], "blocked")

    def test_reject_incomplete_or_foreign_runtime(self):
        for change in ({"smoke": True}, {"source": {"commit": COMMIT, "dirty": True}},
                       {"cases": corpus()["cases"][:-1]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                PERF["assess"](corpus() | change, COMMIT, IMAGE)
        report = corpus()
        report["cases"][-1]["trials"] = [{"image": "sha256:" + "c" * 64}] * 3
        with self.assertRaises(ValueError):
            PERF["assess"](report, COMMIT, IMAGE)
        for metric in (stats(0), stats(20, float("nan")), stats(20) | {"min": 100}):
            with self.assertRaises(ValueError):
                PERF["distribution_gate"](metric, 20, 500)


class StableGateTests(unittest.TestCase):
    def record(self):
        return json.loads((ROOT / "docs/evidence/r16-stable-gates.json").read_text(encoding="utf-8"))

    def test_current_record_and_missing_gates(self):
        record = self.record()
        result = STABLE["assess"](record, COMMIT)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(len(result["open_gates"]), 10)
        self.assertFalse(result["publication_authorized"])
        with self.assertRaises(ValueError):
            STABLE["assess"](record | {"gates": record["gates"][:-1]}, COMMIT)

    def test_synthetic_complete_records_never_authorize_publication(self):
        record = self.record()
        record["candidate_commit"] = COMMIT
        for gate in record["gates"]:
            gate.update(status="accepted", reviewer="synthetic-test-only", reviewed_commit=COMMIT,
                        evidence=["https://example.invalid/synthetic"])
        result = STABLE["assess"](record, COMMIT)
        self.assertEqual(result["status"], "records_complete")
        self.assertFalse(result["independent_evidence_authenticated"])
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(STABLE["assess"](record, "c" * 40)["status"], "blocked")
        for field, value in (("reviewed_commit", "c" * 40), ("evidence", []), ("reviewer", ""),
                             ("requirement", "weakened gate")):
            invalid = copy.deepcopy(record)
            invalid["gates"][0][field] = value
            with self.assertRaises(ValueError):
                STABLE["assess"](invalid, COMMIT)
