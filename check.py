import argparse
import json
from pathlib import Path

from engine import evaluate
from contracts import read_document, upgrade_legacy


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description="Assess schema change evidence from isolated PostgreSQL rehearsals.")
    parser.add_argument("fixture", type=Path)
    options = parser.parse_args()
    try:
        data = read_document(options.fixture)
        upgrade_legacy(data, "check")
        findings = evaluate(data, options.fixture)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print(json.dumps({"status": "invalid_input", "findings": []}))
        return 2
    status = "findings" if findings else "ok"
    print(json.dumps({"status": status, "findings": findings}, sort_keys=True))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
