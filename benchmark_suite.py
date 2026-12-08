"""Reproducible synthetic benchmarks; no production performance claims."""
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

from contracts import ContractError, read_document
from engine import evaluate
from rehearse import Sandbox, rehearse_in_sandbox, seed_sql
from runtime_image import resolve_runtime, BASE_IMAGE, recipe_sha256
from schema_api import run_request
from schema_rehearsal import Parser, encode, export_new

VERSION = 1
OFFLINE_CASES = [(1, 8), (40, 16), (250, 32)]
LIVE_CASES = [("additive", 100, 1), ("index", 10000, 1),
              ("additive", 10000, 4), ("destructive", 100, 1),
              ("rollback", 100, 1)]
HOLD_MS = 2000
BUDGET_MS = 10000


def distribution(samples):
    if not samples:
        return None
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in samples):
        raise ValueError("invalid measurement")
    values = sorted(samples)
    def nearest(p):
        return values[math.ceil(p * len(values)) - 1]
    return {"n": len(values), "min": values[0], "p50": statistics.median(values),
            "p95": nearest(.95), "p99": nearest(.99), "max": values[-1],
            "mean": statistics.fmean(values)}


def machine(mode):
    cpu_model = None
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                cpu_model = line.partition(":")[2].strip()
                break
    except OSError:
        pass
    memory = None
    try:
        memory = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                          if line.startswith("MemTotal:"))) * 1024
    except (OSError, ValueError, StopIteration):
        pass
    docker = None
    if mode in ("live", "all"):
        try:
            docker = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"],
                                    capture_output=True, text=True, timeout=5, check=True).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return {"os": platform.system(), "release": platform.release(), "arch": platform.machine(),
            "python": platform.python_version(), "cpu_model": cpu_model,
            "logical_cpus": os.cpu_count(), "memory_bytes": memory, "docker_server": docker}


def revision():
    try:
        result = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                text=True, timeout=5, check=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                               text=True, timeout=5, check=True)
        return {"commit": result.stdout.strip(), "dirty": bool(dirty.stdout.strip())}
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "dirty": None}


def fixture(tables, columns):
    names = ["c" + str(i) for i in range(columns)]
    before = {"t" + str(i): list(names) for i in range(tables)}
    after = {name: values[:-1] for name, values in before.items()}
    return {"before": before, "after": after,
            "required_by_old_client": {name: [names[-1]] for name in before},
            "lock_ms": 220, "lock_budget_ms": 200}


def digest(document):
    return hashlib.sha256(encode(document).encode("utf-8")).hexdigest()


def timed(fn, iterations):
    fn()  # unmeasured warmup
    wall, cpu = [], []
    for _ in range(iterations):
        start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
        fn()
        cpu.append((time.process_time_ns() - cpu_start) / 1e6)
        wall.append((time.perf_counter_ns() - start) / 1e6)
    # Allocation tracing has substantial overhead; do not mix with latency trials.
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {"wall_ms": distribution(wall), "python_cpu_ms": distribution(cpu),
            "python_traced_peak_bytes": peak, "operations_per_second": iterations * 1000 / sum(wall)}


def offline_case(tables, columns, iterations):
    data = fixture(tables, columns)
    request = {"schema_version": 1, "mode": "check", "input": data}
    expected = 2 * tables + 1

    def core():
        findings = evaluate(data, None)
        if len(findings) != expected:
            raise RuntimeError("offline correctness check failed")

    def api():
        report = run_request(request)
        if report["status"] != "findings" or len(report["findings"]) != expected:
            raise RuntimeError("API correctness check failed")

    return {"id": f"offline-{tables}x{columns}", "configuration": {"tables": tables,
            "columns": columns, "iterations": iterations, "fixture_sha256": digest(data)},
            "expected_findings": expected, "core": timed(core, iterations),
            "api": timed(api, iterations)}


def cgroup_metrics(db):
    """Read cgroup v2 counters from the container, not the host Python process."""
    try:
        result = subprocess.run(["docker", "exec", db.name, "cat", "/sys/fs/cgroup/cpu.stat",
                                 "/sys/fs/cgroup/memory.peak"], capture_output=True,
                                text=True, timeout=10, check=True)
        lines = result.stdout.splitlines()
        cpu = next(int(line.split()[1]) for line in lines if line.startswith("usage_usec "))
        peak = int(lines[-1])
        if cpu < 0 or peak < 0:
            raise ValueError("invalid counter")
        return {"container_cpu_ms": cpu / 1000, "container_memory_peak_bytes": peak}
    except (OSError, subprocess.SubprocessError, StopIteration, ValueError, IndexError):
        return {"container_cpu_ms": None, "container_memory_peak_bytes": None}


def live_trial(scenario, rows, workers):
    start = time.perf_counter()
    telemetry = {}
    with Sandbox() as db:
        ready = time.perf_counter()
        db.value(seed_sql(rows))
        seeded = time.perf_counter()
        report = rehearse_in_sandbox(db, scenario, BUDGET_MS, rows, workers, HOLD_MS,
                                     BUDGET_MS, telemetry=telemetry)
        measured = time.perf_counter()
        counters = cgroup_metrics(db)
        teardown_start = time.perf_counter()
    end = time.perf_counter()
    expected = "findings" if scenario in ("destructive", "rollback") else "ok"
    codes = {f["code"] for f in report["findings"]}
    expected_code = {"destructive": "column_removed", "rollback": "migration_failed"}.get(scenario)
    if (report["status"] != expected or (expected_code and expected_code not in codes)
            or report["before"]["row_count"] != rows
            or report["workload"]["baseline_workers"] != workers
            or not report["workload"]["lock_wait_samples"]
            or telemetry["execution_failures"]
            or "lock_measurement_incomplete" in codes):
        raise RuntimeError("live correctness check failed")
    elapsed = telemetry["workload_seconds"]
    if elapsed <= 0 or not telemetry["query_latency_ms"]:
        raise RuntimeError("missing workload measurements")
    return {"startup_ms": (ready - start) * 1000, "seed_ms": (seeded - ready) * 1000,
            "rehearsal_ms": (measured - seeded) * 1000, "cleanup_ms": (end - teardown_start) * 1000,
            "total_ms": (measured - start + end - teardown_start) * 1000,
            "migration_ms": report["migration"]["elapsed_ms"], "query_latency_ms": telemetry["query_latency_ms"],
            "workload_seconds": elapsed, "query_invocations": report["workload"]["queries"],
            "query_errors": report["workload"]["errors"], "lock": report["lock"],
            "lock_wait_samples": report["workload"]["lock_wait_samples"],
            "postgres_version": report["postgres_version"], "image": report["image"], "status": report["status"], **counters}


def live_case(scenario, rows, workers, repetitions):
    trials = [live_trial(scenario, rows, workers) for _ in range(repetitions)]
    image = trials[0]["image"]
    if any(t["image"] != image for t in trials):
        raise RuntimeError("runtime changed during benchmark")
    metrics = {}
    for key in ("startup_ms", "seed_ms", "rehearsal_ms", "cleanup_ms", "total_ms",
                "migration_ms", "container_cpu_ms", "container_memory_peak_bytes"):
        values = [trial[key] for trial in trials]
        metrics[key] = distribution(values) if all(v is not None for v in values) else None
    metrics["query_latency_ms"] = distribution([v for trial in trials for v in trial["query_latency_ms"]])
    metrics["query_invocations_per_second"] = sum(t["query_invocations"] for t in trials) / sum(t["workload_seconds"] for t in trials)
    return {"id": f"live-{scenario}-{rows}-{workers}", "configuration": {"scenario": scenario,
            "rows": rows, "workers": workers, "hold_ms": HOLD_MS, "budget_ms": BUDGET_MS,
            "repetitions": repetitions, "image": image, "base_image": BASE_IMAGE, "recipe_sha256": recipe_sha256()}, "metrics": metrics, "trials": trials}


def collect(mode, iterations, repetitions, smoke):
    cases = []
    if mode in ("offline", "all"):
        cases.extend(offline_case(t, c, iterations) for t, c in OFFLINE_CASES)
    if mode in ("live", "all"):
        live = LIVE_CASES[:1] if smoke else LIVE_CASES
        expected_image = resolve_runtime()
        for s, r, w in live:
            case = live_case(s, r, w, repetitions)
            if case["configuration"]["image"] != expected_image:
                raise RuntimeError("runtime changed during benchmark corpus")
            cases.append(case)
    return {"benchmark_version": VERSION, "mode": mode, "smoke": smoke,
            "machine": machine(mode), "source": revision(), "cases": cases}


def regression_metrics(case):
    if case["id"].startswith("offline-"):
        return {"core_wall_p50": case["core"]["wall_ms"]["p50"],
                "api_wall_p50": case["api"]["wall_ms"]["p50"],
                "api_wall_p95": case["api"]["wall_ms"]["p95"]}
    return {"total_p50": case["metrics"]["total_ms"]["p50"],
            "migration_p50": case["metrics"]["migration_ms"]["p50"],
            "query_p95": case["metrics"]["query_latency_ms"]["p95"]}


def compare(baseline, current, percent):
    if (baseline["benchmark_version"] != VERSION or current["benchmark_version"] != VERSION
            or baseline["smoke"] is not False or current["smoke"] is not False
            or baseline["mode"] != current["mode"] or baseline["machine"] != current["machine"]):
        raise ContractError("incomparable_benchmark")
    for document in (baseline, current):
        if document.get("source", {}).get("dirty") is not False or not document["source"].get("commit"):
            raise ContractError("incomparable_benchmark")
    old, new = baseline["cases"], current["cases"]
    if not old or len(old) != len(new) or len({c["id"] for c in old}) != len(old):
        raise ContractError("incomparable_benchmark")
    findings = []
    for a, b in zip(old, new):
        if a["id"] != b["id"] or a["configuration"] != b["configuration"]:
            raise ContractError("incomparable_benchmark")
        if a["id"].startswith("live-"):
            if [t["postgres_version"] for t in a["trials"]] != [t["postgres_version"] for t in b["trials"]]:
                raise ContractError("incomparable_benchmark")
        before, after = regression_metrics(a), regression_metrics(b)
        floor = 0.1 if a["id"].startswith("offline-") else 50
        for metric, previous in before.items():
            value = after[metric]
            if any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in (previous, value)):
                raise ContractError("invalid_measurement")
            if value - previous > floor and value > previous * (1 + percent / 100):
                findings.append({"case": a["id"], "metric": metric, "before_ms": previous,
                                 "after_ms": value, "increase_percent": (value / previous - 1) * 100})
    return {"benchmark_version": VERSION, "status": "regression" if findings else "ok",
            "threshold_percent": percent, "findings": findings}


def main(argv=None):
    parser = Parser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--mode", choices=("offline", "live", "all"), default="offline")
    run.add_argument("--iterations", type=int, default=30)
    run.add_argument("--repetitions", type=int, default=3)
    run.add_argument("--smoke", action="store_true")
    run.add_argument("--output", type=Path)
    comp = commands.add_parser("compare")
    comp.add_argument("baseline", type=Path)
    comp.add_argument("current", type=Path)
    comp.add_argument("--threshold-percent", type=int, default=25)
    comp.add_argument("--output", type=Path)
    try:
        args = parser.parse_args(argv)
        if args.command == "run":
            if not 1 <= args.iterations <= 200 or not 1 <= args.repetitions <= 10:
                raise ContractError("invalid_arguments")
            if not args.smoke and (args.iterations < 20 or args.repetitions < 3):
                raise ContractError("insufficient_samples")
            document = collect(args.mode, args.iterations, args.repetitions, args.smoke)
            code = 0
        else:
            if not 1 <= args.threshold_percent <= 1000:
                raise ContractError("invalid_arguments")
            document = compare(read_document(args.baseline, 16 * 1024 * 1024),
                               read_document(args.current, 16 * 1024 * 1024),
                               args.threshold_percent)
            code = int(bool(document["findings"]))
        payload = encode(document)
        if args.output:
            export_new(args.output, payload)
        print(payload, end="")
        return code
    except (ContractError, OSError, ValueError, RuntimeError, TypeError, KeyError, IndexError,
            AttributeError, subprocess.SubprocessError, OverflowError) as exc:
        print(encode({"benchmark_version": VERSION, "status": "error",
                      "error": exc.code if isinstance(exc, ContractError) else "benchmark_failed"}), end="")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
