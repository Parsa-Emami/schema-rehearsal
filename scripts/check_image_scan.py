"""Read a Trivy image report and fail closed on missing coverage or high findings."""
import argparse
import hashlib
import json
from pathlib import Path

from datetime import datetime, timezone
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contracts import read_bytes, bounded_tree, unique_object, reject_constant
from rehearse import IMAGE


def assess(document):
    if not isinstance(document, dict) or document.get("ArtifactType") != "container_image":
        raise ValueError("missing container scan")
    if document.get("ArtifactName") != IMAGE:
        raise ValueError("unexpected image reference")
    results = document.get("Results")
    if not isinstance(results, list) or not results:
        raise ValueError("missing image scan results")
    if not any(item.get("Class") == "os-pkgs" and item.get("Type")
               and isinstance(item.get("Packages"), list) and item["Packages"] for item in results):
        raise ValueError("missing OS package coverage")
    findings = {}
    for item in results:
        vulnerabilities = item.get("Vulnerabilities") or []
        if not isinstance(vulnerabilities, list):
            raise ValueError("invalid scan findings")
        for finding in vulnerabilities:
            severity = finding["Severity"]
            if severity not in ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"):
                raise ValueError("invalid severity")
            key = (finding["VulnerabilityID"], finding["PkgName"], finding["InstalledVersion"], severity)
            findings[key] = {"id": key[0], "package": key[1], "installed": key[2], "severity": key[3]}
    counts = {severity: sum(key[3] == severity for key in findings)
              for severity in ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL")}
    return {"status": "blocked" if counts["HIGH"] or counts["CRITICAL"] else "no_high_or_critical_reported",
            "image": IMAGE, "counts": counts,
            "blocking_findings": [findings[key] for key in sorted(findings) if key[3] in ("HIGH", "CRITICAL")]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        raw = read_bytes(args.report, limit=16 * 1024 * 1024)
        report = bounded_tree(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                                         parse_constant=reject_constant))
        result = assess(report)
        result["scan_report_sha256"] = hashlib.sha256(raw).hexdigest()
        result["checked_at_utc"] = datetime.now(timezone.utc).isoformat()
        print(json.dumps(result, sort_keys=True))
        return int(result["status"] == "blocked")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        print(json.dumps({"status": "error", "error": "invalid_or_missing_scan_evidence"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
