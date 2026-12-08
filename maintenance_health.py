"""Aggregate maintenance results without retaining user content or authorizing releases."""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from community_metrics import summarize
from contracts import read_document
from schema_rehearsal import encode, export_new

CHECKS = ("tests", "archive-platforms", "supply-chain")
RESULTS = frozenset(("success", "failure", "cancelled", "skipped"))
TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(beta|rc)\.([1-9][0-9]*))?")


def commit(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("invalid source commit")
    return value


def release_inventory(releases):
    if not isinstance(releases, list) or len(releases) > 10000:
        raise ValueError("invalid release inventory")
    seen = set()
    counts = {"drafts": 0, "published_prereleases": 0, "published_stable_named": 0,
              "published_other": 0}
    for item in releases:
        if not isinstance(item, dict):
            raise ValueError("invalid release")
        identity = item.get("id")
        if type(identity) is not int or identity <= 0 or identity in seen:
            raise ValueError("invalid or duplicate release identity")
        seen.add(identity)
        tag = item.get("tag_name")
        draft, prerelease = item.get("draft"), item.get("prerelease")
        if not isinstance(tag, str) or not tag or len(tag) > 1024 or type(draft) is not bool or type(prerelease) is not bool:
            raise ValueError("invalid release metadata")
        if draft:
            counts["drafts"] += 1
        elif prerelease:
            counts["published_prereleases"] += 1
        elif TAG.fullmatch(tag) and "-" not in tag:
            counts["published_stable_named"] += 1
        else:
            counts["published_other"] += 1
    counts["published_total"] = sum(counts[k] for k in counts if k.startswith("published_"))
    return counts


def assess(checks, source, main, repo, issues, releases):
    source, main = commit(source), commit(main)
    if not isinstance(checks, dict) or set(checks) != set(CHECKS):
        raise ValueError("missing or unknown check")
    if any(not isinstance(v, str) or v not in RESULTS for v in checks.values()):
        raise ValueError("invalid check result")
    metrics = summarize(repo, issues)
    inventory = release_inventory(releases)
    current = source == main
    passing = all(checks[k] == "success" for k in CHECKS)
    return {"maintenance_version": 1, "observed_at_utc": datetime.now(timezone.utc).isoformat(),
            "status": "checks_passed" if current and passing else "attention_required",
            "source_commit": source, "observed_main_commit": main, "current_main": current,
            "checks": {k: checks[k] for k in CHECKS}, "community": metrics,
            "releases": inventory, "release_artifacts_verified": False,
            "independent_acceptance_verified": False, "publication_authorized": False,
            "scope": "One hosted run and supplied public metadata; not an SLA or a security certification."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checks", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--main", required=True)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--issues", type=Path, required=True)
    parser.add_argument("--releases", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = assess(read_document(args.checks), args.source, args.main, read_document(args.repo),
                        read_document(args.issues, 16 * 1024 * 1024),
                        read_document(args.releases, 16 * 1024 * 1024))
        payload = encode(result)
        if args.output:
            export_new(args.output, payload)
        print(payload, end="")
        return int(result["status"] != "checks_passed")
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        print(json.dumps({"maintenance_version": 1, "status": "error", "error": "invalid_or_incomplete_evidence",
                          "publication_authorized": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
