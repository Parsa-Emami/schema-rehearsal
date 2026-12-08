"""Restricted Flyway-style SQL import and cumulative PostgreSQL rehearsal."""
import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path

from contracts import ContractError, read_document, validate_report
from rehearse import Sandbox, SCENARIOS, rehearse_in_sandbox, seed_sql
from schema_rehearsal import Parser, encode, export_new

NAME = re.compile(r"V([0-9]{1,9})__([A-Za-z0-9][A-Za-z0-9_-]{0,79})\.sql", re.ASCII)
MAX_FILES = 8
MAX_BYTES = 4096
ADAPTER = "flyway-style-sql"
# Execute only internal constants; imported SQL is never sent to PostgreSQL.
SQL_SCENARIOS = {sql: name for name, (sql, _, _) in SCENARIOS.items()}
FIXTURE = {"rows": 100, "workers": 1, "hold_ms": 2000,
           "query_budget_ms": 10000, "lock_budget_ms": 10000}


def read_migration(directory_fd, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(name, flags, dir_fd=directory_fd)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ContractError("invalid_file")
        raw = stream.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise ContractError("invalid_file_size")
    try:
        sql = raw.decode("utf-8").strip()
    except UnicodeError as exc:
        raise ContractError("invalid_encoding") from exc
    if sql not in SQL_SCENARIOS:
        raise ContractError("unsupported_sql")
    return raw, SQL_SCENARIOS[sql]


def discover(directory):
    """A flat, bounded, local directory of integer-versioned SQL files."""
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ContractError("unsupported_platform")
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        entries = []
        versions = set()
        with os.scandir(fd) as iterator:
            for entry in iterator:
                if len(entries) >= MAX_FILES:
                    raise ContractError("too_many_migrations")
                match = NAME.fullmatch(entry.name)
                if not match:
                    raise ContractError("unsupported_filename")
                version = int(match.group(1))
                if version == 0 or version in versions:
                    raise ContractError("duplicate_or_invalid_version")
                versions.add(version)
                raw, scenario = read_migration(fd, entry.name)
                entries.append({"version": version, "filename": entry.name,
                                "sha256": hashlib.sha256(raw).hexdigest(),
                                "bytes": len(raw), "scenario": scenario})
        if not entries:
            raise ContractError("empty_plan")
        return {"integration_version": 1, "adapter": ADAPTER,
                "fixture": dict(FIXTURE),
                "migrations": sorted(entries, key=lambda item: item["version"])}
    finally:
        os.close(fd)


def validate_plan(plan):
    if type(plan) is not dict or set(plan) != {"integration_version", "adapter", "fixture", "migrations"}:
        raise ContractError("invalid_plan")
    if type(plan["integration_version"]) is not int or plan["integration_version"] != 1 or plan["adapter"] != ADAPTER:
        raise ContractError("invalid_plan")
    if type(plan["fixture"]) is not dict or plan["fixture"] != FIXTURE or any(type(v) is not int for v in plan["fixture"].values()):
        raise ContractError("invalid_plan")
    items = plan["migrations"]
    if type(items) is not list or not 1 <= len(items) <= MAX_FILES:
        raise ContractError("invalid_plan")
    prior = 0
    for item in items:
        if type(item) is not dict or set(item) != {"version", "filename", "sha256", "bytes", "scenario"}:
            raise ContractError("invalid_plan")
        name = item["filename"]
        match = NAME.fullmatch(name) if type(name) is str else None
        version = item["version"]
        if (not match or type(version) is not int or not prior < version == int(match.group(1))
                or type(item["sha256"]) is not str or not re.fullmatch("[0-9a-f]{64}", item["sha256"])
                or type(item["bytes"]) is not int or not 1 <= item["bytes"] <= MAX_BYTES
                or type(item["scenario"]) is not str or item["scenario"] not in SCENARIOS):
            raise ContractError("invalid_plan")
        prior = version


def run_plan(plan):
    """Apply ordered, supported steps in one fresh sandbox; stop on non-pass."""
    validate_plan(plan)
    result = {"integration_version": 1, "adapter": ADAPTER, "status": "ok",
              "plan": plan, "steps": [], "error": None}
    with Sandbox() as db:
        db.value(seed_sql(FIXTURE["rows"]))
        for item in plan["migrations"]:
            try:
                live = rehearse_in_sandbox(db, item["scenario"], FIXTURE["query_budget_ms"],
                                            FIXTURE["rows"], FIXTURE["workers"],
                                            FIXTURE["hold_ms"], FIXTURE["lock_budget_ms"])
                report = validate_report({"schema_version": 1, "mode": "rehearse",
                                          "status": live["status"], "findings": live["findings"],
                                          "evidence": {k: v for k, v in live.items()
                                                       if k not in ("status", "findings")},
                                          "error": None})
            except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
                result["status"] = "error"
                result["error"] = {"code": "execution_failed", "version": item["version"]}
                break
            result["steps"].append({"version": item["version"], "sha256": item["sha256"],
                                    "report": report})
            if report["status"] != "ok":
                result["status"] = "findings"
                break
    return result


def parser():
    root = Parser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for command in ("plan", "run"):
        sub = commands.add_parser(command)
        sub.add_argument("directory", type=Path)
        sub.add_argument("--output", type=Path)
        if command == "run":
            sub.add_argument("--expect", type=Path, required=True,
                             help="previously reviewed plan JSON")
    return root


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        plan = discover(args.directory)
        if args.command == "plan":
            document, code = plan, 0
        else:
            expected = read_document(args.expect, limit=65536)
            # Canonical comparison also distinguishes boolean from integer values.
            if encode(expected) != encode(plan):
                raise ContractError("plan_mismatch")
            document = run_plan(plan)
            code = {"ok": 0, "findings": 1, "error": 2}[document["status"]]
        payload = encode(document)
        if args.output is not None:
            try:
                export_new(args.output, payload)
            except OSError as exc:
                raise ContractError("export_failed") from exc
        print(payload, end="")
        return code
    except ContractError as exc:
        code = exc.code
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        code = "integration_failed"
    print(encode({"integration_version": 1, "adapter": ADAPTER, "status": "error",
                  "plan": None, "steps": [], "error": {"code": code}}), end="")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
