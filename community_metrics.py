"""Summarize a supplied public GitHub snapshot; no network or identity retention."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from contracts import read_document

REPOSITORY = "Parsa-Emami/schema-rehearsal"


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("invalid counter")
    return value


def summarize(repo, issues):
    if not isinstance(repo, dict) or repo.get("full_name") != REPOSITORY:
        raise ValueError("unexpected repository")
    if not isinstance(issues, list) or len(issues) > 10000:
        raise ValueError("invalid issue list")
    seen = set()
    prs = 0
    for issue in issues:
        if (not isinstance(issue, dict) or issue.get("state") != "open"
                or type(issue.get("number")) is not int or issue["number"] <= 0
                or issue["number"] in seen
                or issue.get("repository_url") != "https://api.github.com/repos/" + REPOSITORY):
            raise ValueError("invalid or duplicate issue")
        seen.add(issue["number"])
        prs += int("pull_request" in issue)
    total = count(repo["open_issues_count"])
    if len(issues) != total:
        raise ValueError("incomplete or changed snapshot; fetch all open issue pages again")
    return {"measurement_version": 1, "repository": REPOSITORY,
            "summarized_at_utc": datetime.now(timezone.utc).isoformat(),
            "stars": count(repo["stargazers_count"]), "forks": count(repo["forks_count"]),
            "subscribers": count(repo["subscribers_count"]),
            "open_issues_count_including_prs": total, "open_prs": prs,
            "open_non_pr_issues": total - prs, "external_contributor_count": None,
            "independent_users": None, "downloads": None,
            "coverage": "supplied public snapshot; count reconciliation only; not authenticated"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("open_issues", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(summarize(read_document(args.repository),
                                   read_document(args.open_issues, 16 * 1024 * 1024)), sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print(json.dumps({"measurement_version": 1, "status": "error", "error": "invalid_snapshot"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
