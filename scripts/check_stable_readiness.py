"""Validate stable review records; never publish or treat records as cryptographic proof."""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contracts import read_document

REQUIREMENTS = {
    "S01": "Published and independently verified beta release",
    "S02": "Exact stable candidate main CI, CodeQL and protected branch evidence",
    "S03": "Independent product scope and architecture review (R01–R05)",
    "S04": "Independent security, runtime provenance and package inventory review",
    "S05": "Independent user onboarding and workspace pilot",
    "S06": "Contract compatibility and supported-platform/accessibility review",
    "S07": "Controlled-host benchmark comparison and reliability review",
    "S08": "Upgrade/rollback and maintenance policy acceptance",
    "S09": "Stable archive, SBOM and signed attestation verification",
    "S10": "Maintainer approval of exact stable candidate and publication decision",
}
GATES = tuple(REQUIREMENTS)
ROOT = Path(__file__).resolve().parents[1]


def is_commit(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def evidence_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        return False
    parsed = urlsplit(value)
    return parsed.scheme == "https" and bool(parsed.hostname) and parsed.username is None and parsed.password is None


def assess(record, candidate=None):
    if (not isinstance(record, dict) or set(record) != {"readiness_version", "target", "candidate_commit", "gates"}
            or type(record["readiness_version"]) is not int or record["readiness_version"] != 1
            or record["target"] != "v1.0.0"):
        raise ValueError("invalid gate record")
    source = record["candidate_commit"]
    if source is not None and not is_commit(source):
        raise ValueError("invalid candidate")
    if candidate is not None and not is_commit(candidate):
        raise ValueError("invalid expected candidate")
    gates = record["gates"]
    if not isinstance(gates, list) or tuple(g["id"] for g in gates) != GATES:
        raise ValueError("missing or duplicate gate")
    blocked = []
    for gate in gates:
        if set(gate) != {"id", "requirement", "status", "reviewer", "evidence", "reviewed_commit"}:
            raise ValueError("invalid gate fields")
        if gate["requirement"] != REQUIREMENTS[gate["id"]]:
            raise ValueError("stable gate requirement changed")
        if gate["status"] == "open":
            if gate["reviewer"] is not None or gate["reviewed_commit"] is not None or gate["evidence"] != []:
                raise ValueError("open gate must not claim approval")
            blocked.append(gate["id"])
        elif gate["status"] == "accepted":
            if (source is None or gate["reviewed_commit"] != source
                    or not isinstance(gate["reviewer"], str) or not 1 <= len(gate["reviewer"].strip()) <= 128
                    or not isinstance(gate["evidence"], list) or not 1 <= len(gate["evidence"]) <= 20
                    or not all(evidence_url(link) for link in gate["evidence"])):
                raise ValueError("unbound or incomplete acceptance")
        else:
            raise ValueError("invalid gate status")
    matches = source is not None and source == candidate
    return {"readiness_version": 1, "target": record["target"], "candidate_commit": source,
            "expected_commit": candidate, "status": "records_complete" if matches and not blocked else "blocked",
            "open_gates": blocked, "candidate_matches": matches,
            "independent_evidence_authenticated": False, "publication_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, default=ROOT / "docs/evidence/r16-stable-gates.json")
    parser.add_argument("--commit")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    try:
        result = assess(read_document(args.record), args.commit)
        print(json.dumps(result, sort_keys=True))
        return 0 if args.validate_only or result["status"] == "records_complete" else 1
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        print(json.dumps({"readiness_version": 1, "status": "error", "error": "invalid_gate_record"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
