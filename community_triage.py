"""Read-only, deterministic issue triage recommendations; never modify GitHub."""
import argparse
import json
import sys
from pathlib import Path
from contracts import read_document

LABELS = frozenset(("bug", "documentation", "enhancement", "question", "accessibility",
                    "good first issue", "help wanted", "duplicate", "invalid", "wontfix"))


def classify(issue):
    if not isinstance(issue, dict) or type(issue.get("number")) is not int or issue["number"] <= 0:
        raise ValueError("invalid issue")
    labels = issue.get("labels", [])
    if not isinstance(labels, list) or len(labels) > 100:
        raise ValueError("invalid labels")
    names = set()
    for label in labels:
        if not isinstance(label, dict) or not isinstance(label.get("name"), str):
            raise ValueError("invalid label")
        names.add(label["name"])
    title, body = issue.get("title"), issue.get("body")
    if not isinstance(title, str) or (body is not None and not isinstance(body, str)):
        raise ValueError("invalid issue text")
    body = body or ""
    if len(title) > 1024 or len(body) > 131072:
        raise ValueError("issue too large")
    # Conservative routing only. No raw text is reproduced, logged or executed.
    lower = (title + "\n" + body).lower()
    security_terms = ("vulnerability", "security exploit", "credential leak", "secret leak",
                      "private key", "access token", "api key")
    if any(term in lower for term in security_terms):
        route = "private_security_review"
        recommendations = []
        checks = ["maintainer_review_without_quoting_sensitive_content"]
    elif "bug" in names or "## reproduction with synthetic input" in lower:
        route = "bug_reproduction"
        recommendations = ["bug"]
        checks = ["confirm_synthetic_reproduction", "confirm_expected_and_actual", "confirm_revision"]
    elif "enhancement" in names:
        route = "scope_review"
        recommendations = ["enhancement"]
        checks = ["confirm_user_problem", "check_local_scope_and_compatibility"]
    elif "documentation" in names or "accessibility" in names:
        route = "documentation_review"
        recommendations = sorted(names & {"documentation", "accessibility"})
        checks = ["confirm_reproducible_observation"]
    else:
        route = "manual_triage"
        recommendations = []
        checks = ["classify_and_request_minimal_reproduction"]
    return {"triage_version": 1, "issue": issue["number"], "route": route,
            "recommended_labels": recommendations, "existing_known_labels": sorted(names & LABELS),
            "checks": checks, "automatic_mutation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    args = parser.parse_args()
    try:
        event = read_document(args.event)
        issue = event.get("issue")
        if not isinstance(issue, dict) or "pull_request" in issue:
            raise ValueError("expected issue event")
        print(json.dumps(classify(issue), sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print(json.dumps({"triage_version": 1, "status": "error", "error": "invalid_issue_event"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
