"""Internal CI experiment: exercise an immutable local derivative, not a v1 report."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rehearse import Sandbox, SCENARIOS, rehearse_in_sandbox, seed_sql


def probe(image):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("expected immutable local image ID")

    class Candidate(Sandbox):
        runtime_options = ("--user", "70:70", "--cap-drop", "ALL",
                           "--tmpfs", "/var/lib/postgresql/data:rw,nosuid,nodev,uid=70,gid=70,mode=0700,size=256m")

    Candidate.image = image
    evidence = []
    for scenario in SCENARIOS:
        with Candidate() as db:
            db.value(seed_sql(100))
            report = rehearse_in_sandbox(db, scenario, 10000, 100, 1, 2000, 10000)
            expected = "findings" if scenario in ("destructive", "data-change", "rollback") else "ok"
            if report["image"] != image or report["status"] != expected:
                raise RuntimeError("candidate scenario failed: " + scenario)
            if not report["workload"]["lock_wait_samples"] or not report["workload"]["baseline_workers"]:
                raise RuntimeError("candidate observation incomplete: " + scenario)
            if scenario == "rollback" and report["before"] != report["after"]:
                raise RuntimeError("candidate rollback changed evidence")
            evidence.append({"scenario": scenario, "status": report["status"],
                             "migration": report["migration"]["outcome"],
                             "lock_wait_samples": report["workload"]["lock_wait_samples"],
                             "findings": report["findings"]})
    return {"experiment_version": 1, "status": "ok", "local_image_id": image,
            "scope": "unpublished non-root derivative", "scenarios": evidence}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_id")
    args = parser.parse_args()
    try:
        print(json.dumps(probe(args.image_id), sort_keys=True))
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        print(json.dumps({"status": "error", "type": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
