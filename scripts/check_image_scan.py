"""Read a Trivy image report and fail closed on missing coverage or high findings."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from datetime import datetime, timezone
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contracts import read_bytes, bounded_tree, unique_object, reject_constant
from rehearse import IMAGE


def assess(document, expected_image=IMAGE, image_id=None):
    if not isinstance(document, dict) or document.get("ArtifactType") != "container_image":
        raise ValueError("missing container scan")
    if document.get("ArtifactName") != expected_image:
        raise ValueError("unexpected image reference")
    if image_id is not None and (not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id)
                                 or document.get("Metadata", {}).get("ImageID") != image_id):
        raise ValueError("local image identity mismatch")
    results = document.get("Results")
    if not isinstance(results, list) or not results or any(not isinstance(item, dict) for item in results):
        raise ValueError("missing or malformed image scan results")
    if not any(item.get("Class") == "os-pkgs" and item.get("Type")
               and isinstance(item.get("Packages"), list) and item["Packages"] for item in results):
        raise ValueError("missing OS package coverage")
    findings = {}
    targets = {}
    for item in results:
        target = item.get("Target")
        vulnerabilities = item.get("Vulnerabilities")
        if vulnerabilities is None:
            vulnerabilities = []  # Trivy can omit or null an empty result.
        if not isinstance(vulnerabilities, list):
            raise ValueError("invalid scan findings")
        for finding in vulnerabilities:
            if not isinstance(finding, dict):
                raise ValueError("malformed vulnerability")
            severity = finding["Severity"]
            if severity not in ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"):
                raise ValueError("invalid severity")
            key = (finding["VulnerabilityID"], finding["PkgName"], finding["InstalledVersion"], severity)
            if any(not isinstance(value, str) or not value.strip() for value in key):
                raise ValueError("malformed vulnerability identity")
            findings[key] = {"id": key[0], "package": key[1], "installed": key[2], "severity": key[3]}
            if severity in ("HIGH", "CRITICAL") and isinstance(target, str):
                targets.setdefault(key, set()).add(target[:512])
    counts = {severity: sum(key[3] == severity for key in findings)
              for severity in ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")}
    return {"status": "blocked" if counts["HIGH"] or counts["CRITICAL"] else "no_high_or_critical_reported",
            "image": expected_image, "local_image_id": image_id, "counts": counts,
            "blocking_findings": [findings[key] | {"scan_targets": sorted(targets.get(key, set()))}
                                  for key in sorted(findings) if key[3] in ("HIGH", "CRITICAL")]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--runtime-image-id", required=True, help="immutable prepared local image ID")
    args = parser.parse_args()
    try:
        raw = read_bytes(args.report, limit=16 * 1024 * 1024)
        report = bounded_tree(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                                         parse_constant=reject_constant))
        result = assess(report, "schema-rehearsal-postgres:local", args.runtime_image_id)
        result["scan_report_sha256"] = hashlib.sha256(raw).hexdigest()
        result["checked_at_utc"] = datetime.now(timezone.utc).isoformat()
        print(json.dumps(result, sort_keys=True))
        return int(result["status"] == "blocked")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        print(json.dumps({"status": "error", "error": "invalid_or_missing_scan_evidence"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
