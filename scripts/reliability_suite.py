"""Bounded repeat/recovery acceptance on the exact prepared local runtime."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rehearse import Sandbox, rehearse_in_sandbox, seed_sql
from runtime_image import resolve_runtime
from schema_rehearsal import export_new, encode

SCENARIOS = ("additive", "constraint", "index", "rollback", "foreign-key", "data-change", "destructive")


def check_absent(name):
    result = subprocess.run(["docker", "ps", "-a", "--filter", "name=^/" + name + "$",
                             "--format", "{{.Names}}"], capture_output=True, text=True,
                            timeout=10, check=True)
    if result.stdout.strip():
        raise RuntimeError("owned sandbox leaked")


def run_cycles(count):
    if type(count) is not int or not 7 <= count <= 30:
        raise ValueError("expected 7 to 30 cycles")
    identity = resolve_runtime()
    observations = []
    start = time.monotonic()
    for index in range(count):
        if time.monotonic() - start > 240:
            raise RuntimeError("cycle suite time budget exceeded")
        scenario = SCENARIOS[index % len(SCENARIOS)]
        workers = 1 + index % 4
        rows = 100 if index % 2 else 1000
        cycle_start = time.monotonic()
        db = Sandbox()
        with db:
            if db.image != identity:
                raise RuntimeError("runtime changed during cycles")
            db.value(seed_sql(rows))
            report = rehearse_in_sandbox(db, scenario, 10000, rows, workers, 2000, 10000)
            expected = "findings" if scenario in ("rollback", "data-change", "destructive") else "ok"
            codes = {f["code"] for f in report["findings"]}
            if (report["status"] != expected or report["before"]["row_count"] != rows
                    or report["workload"]["baseline_workers"] != workers
                    or not report["workload"]["lock_wait_samples"]
                    or "lock_measurement_incomplete" in codes):
                raise RuntimeError("cycle acceptance failed: " + scenario)
            expected_code = {"rollback": "migration_failed", "data-change": "data_preservation_changed",
                             "destructive": "column_removed"}.get(scenario)
            if expected_code and expected_code not in codes:
                raise RuntimeError("expected finding missing")
            if scenario == "rollback" and report["before"] != report["after"]:
                raise RuntimeError("rollback did not preserve baseline")
        check_absent(db.name)
        observations.append({"cycle": index + 1, "scenario": scenario, "workers": workers,
                             "rows": rows, "status": report["status"], "cleanup_confirmed": True,
                             "elapsed_ms": round((time.monotonic() - cycle_start) * 1000, 3)})
    return {"reliability_version": 1, "status": "ok", "image_id": identity,
            "cycles": observations, "elapsed_seconds": round(time.monotonic() - start, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=14)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = run_cycles(args.cycles)
        payload = encode(result)
        if args.output:
            export_new(args.output, payload)
        print(payload, end="")
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({"reliability_version": 1, "status": "error", "error": "cycle_acceptance_failed"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
