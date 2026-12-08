"""Fail on missing or excessive synthetic corpus measurements; not a production SLA."""
import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmark_suite import OFFLINE_CASES, LIVE_CASES
from contracts import read_document

# Generous CI safety ceilings, not measured baseline or production commitments.
OFFLINE_P95_MS = 500
LIVE_TOTAL_P95_MS = 20000
LIVE_QUERY_P95_MS = 8000


def distribution_gate(stats, minimum_count, ceiling):
    if not isinstance(stats, dict) or type(stats.get("n")) is not int or stats["n"] < minimum_count:
        raise ValueError("missing measurement samples")
    values = [stats[key] for key in ("min", "p50", "p95", "p99", "max")]
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("invalid measurement")
    if values != sorted(values):
        raise ValueError("inconsistent measurement")
    return values[2], values[2] <= ceiling


def assess(report, commit, image):
    if (not re.fullmatch(r"[0-9a-f]{40}", commit)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", image)
            or report["benchmark_version"] != 1 or report["mode"] != "all" or report["smoke"] is not False
            or report["source"] != {"commit": commit, "dirty": False}):
        raise ValueError("benchmark source or scope mismatch")
    expected = {f"offline-{t}x{c}": (t, c) for t, c in OFFLINE_CASES}
    live = {f"live-{s}-{r}-{w}": (s, r, w) for s, r, w in LIVE_CASES}
    cases = report["cases"]
    if len(cases) != len(expected) + len(live) or {c["id"] for c in cases} != set(expected) | set(live):
        raise ValueError("missing or duplicate benchmark case")
    checks = []
    for case in cases:
        cid = case["id"]
        config = case["configuration"]
        if cid in expected:
            tables, columns = expected[cid]
            if (config["tables"], config["columns"]) != (tables, columns) or config["iterations"] < 20:
                raise ValueError("offline configuration mismatch")
            stats = [("core_p95", case["core"]["wall_ms"], config["iterations"], OFFLINE_P95_MS),
                     ("api_p95", case["api"]["wall_ms"], config["iterations"], OFFLINE_P95_MS)]
        else:
            scenario, rows, workers = live[cid]
            if ((config["scenario"], config["rows"], config["workers"]) != (scenario, rows, workers)
                    or config["image"] != image or config["repetitions"] < 3
                    or len(case["trials"]) != config["repetitions"]
                    or any(t["image"] != image for t in case["trials"])):
                raise ValueError("live configuration or runtime mismatch")
            stats = [("total_p95", case["metrics"]["total_ms"], config["repetitions"], LIVE_TOTAL_P95_MS),
                     ("query_p95", case["metrics"]["query_latency_ms"], config["repetitions"], LIVE_QUERY_P95_MS)]
        for metric, distribution, samples, ceiling in stats:
            value, passed = distribution_gate(distribution, samples, ceiling)
            checks.append({"case": cid, "metric": metric, "p95_ms": value,
                           "ceiling_ms": ceiling, "passed": passed})
    return {"performance_gate_version": 1, "status": "ok" if all(c["passed"] for c in checks) else "blocked",
            "source_commit": commit, "image_id": image, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    try:
        result = assess(read_document(args.report, limit=16 * 1024 * 1024), args.commit, args.image)
        print(json.dumps(result, sort_keys=True))
        return int(result["status"] != "ok")
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        print(json.dumps({"performance_gate_version": 1, "status": "error", "error": "invalid_benchmark_evidence"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
