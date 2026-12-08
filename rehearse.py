"""Opt-in, synthetic-only PostgreSQL rehearsal in a disposable Docker container."""
import argparse
import json
import math
import re
import sys
from pathlib import Path
import subprocess
import threading
import time
import uuid

from contracts import read_document

from runtime_image import BASE_IMAGE, RUNTIME_OPTIONS, resolve_runtime

IMAGE = BASE_IMAGE  # Backward-compatible name for the build base, not the executable runtime.
SCENARIOS = {
    "additive": ("ALTER TABLE items ADD COLUMN note text;", "SELECT note FROM items LIMIT 1;", True),
    "destructive": ("ALTER TABLE items DROP COLUMN payload;", "SELECT id FROM items LIMIT 1;", True),
    "index": ("CREATE INDEX items_payload_idx ON items(payload);", "SELECT payload FROM items ORDER BY payload LIMIT 1;", True),
    "foreign-key": ("ALTER TABLE item_details ADD CONSTRAINT details_item_fk FOREIGN KEY (item_id) REFERENCES items(id);", "SELECT i.id FROM items i JOIN item_details d ON d.item_id=i.id LIMIT 1;", True),
    "constraint": ("ALTER TABLE items ADD CONSTRAINT payload_nonempty CHECK (length(payload)>0);", "SELECT payload FROM items WHERE length(payload)>0 LIMIT 1;", True),
    "data-change": ("UPDATE item_details SET label='changed' WHERE item_id=1;", "SELECT label FROM item_details LIMIT 1;", True),
    "rollback": ("ALTER TABLE items ADD COLUMN note text; SELECT 1/0;", "SELECT note FROM items LIMIT 1;", False),
}
OLD_CLIENT = "SELECT id, payload FROM items LIMIT 1;"
def seed_sql(rows):
    # Only a bounded, validated integer is interpolated; no user SQL is accepted.
    if type(rows) is not int or not 1 <= rows <= 10000:
        raise ValueError("invalid row count")
    return ("CREATE TABLE items (id integer PRIMARY KEY, payload text NOT NULL); "
            f"INSERT INTO items SELECT n, 'synthetic-' || n FROM generate_series(1, {rows}) AS n; "
            "CREATE TABLE item_details (item_id integer PRIMARY KEY, label text NOT NULL); "
            "INSERT INTO item_details SELECT id, 'detail-' || id FROM items;")


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate fixture field")
        result[key] = value
    return result


def load_fixture(path):
    data = read_document(path, limit=8192)
    if type(data) is not dict or set(data) != {"scenario", "rows", "workers", "hold_ms", "query_budget_ms", "lock_budget_ms"}:
        raise ValueError("unexpected fixture fields")
    if type(data["scenario"]) is not str or data["scenario"] not in SCENARIOS:
        raise ValueError("unknown scenario")
    for key, low, high in (("rows", 1, 10000), ("workers", 1, 4),
                           ("hold_ms", 500, 3000), ("query_budget_ms", 0, 60000),
                           ("lock_budget_ms", 0, 60000)):
        if type(data[key]) is not int or not low <= data[key] <= high:
            raise ValueError("fixture value out of bounds")
    return data

SNAPSHOT = """
SELECT json_build_object(
 'columns', (SELECT json_agg(column_name ORDER BY ordinal_position) FROM information_schema.columns
             WHERE table_schema='public' AND table_name='items'),
 'row_count', (SELECT count(*) FROM items),
 'id_digest', (SELECT md5(string_agg(id::text, ',' ORDER BY id)) FROM items),
 'payload_digest', (SELECT md5(string_agg(to_jsonb(i)->>'payload', ',' ORDER BY id)) FROM items i),
 'details_count', (SELECT count(*) FROM item_details),
 'details_digest', (SELECT md5(json_agg(to_jsonb(d) ORDER BY item_id)::text) FROM item_details d),
 'indexes', (SELECT coalesce(json_agg(indexdef ORDER BY indexname), '[]'::json)
             FROM pg_indexes WHERE schemaname='public' AND tablename IN ('items','item_details')),
 'constraints', (SELECT coalesce(json_agg(conname || ':' || pg_get_constraintdef(oid) ORDER BY conname), '[]'::json)
                 FROM pg_constraint WHERE conrelid IN ('items'::regclass,'item_details'::regclass))
);
"""
LOCK_SAMPLE = """
SELECT json_build_object(
 'wait_ms', (SELECT max(extract(epoch FROM clock_timestamp()-l.waitstart)*1000)
             FROM pg_locks l JOIN pg_stat_activity a ON a.pid=l.pid
             WHERE a.application_name='sr-workload' AND NOT l.granted AND l.waitstart IS NOT NULL
               AND l.relation='items'::regclass),
 'held', EXISTS (SELECT 1 FROM pg_locks l JOIN pg_stat_activity a ON a.pid=l.pid
                 WHERE a.application_name='sr-migration' AND l.granted
                   AND l.mode='AccessExclusiveLock' AND l.relation='items'::regclass)
);
"""


def diagnostic_sqlstate(result):
    """Extract only a bounded SQLSTATE, never raw SQL or stderr."""
    match = re.search(r"(?m)^ERROR:\s+([0-9A-Z]{5}):", result.stderr)
    return match.group(1) if match else "unknown"


def run(args, sql=None, timeout=20):
    return subprocess.run(args, input=sql, text=True, capture_output=True,
                          timeout=timeout, check=False)


class Sandbox:
    image = None
    runtime_options = RUNTIME_OPTIONS

    def __init__(self):
        self.name = "schema-rehearsal-" + uuid.uuid4().hex
        self.created = False

    def __enter__(self):
        # No published ports, host mounts, host database URL or credentials.
        self.image = resolve_runtime()
        self.created = True
        try:
            result = run(["docker", "run", "--pull=never", "--detach", "--rm",
                          "--name", self.name, "--network", "none",
                          "--memory", "512m", "--memory-swap", "512m", "--cpus", "1",
                          "--pids-limit", "128", "--security-opt", "no-new-privileges",
                          "--log-driver", "none",
                          "--env", "POSTGRES_HOST_AUTH_METHOD=trust", *self.runtime_options, self.image], timeout=30)
            if result.returncode:
                raise RuntimeError("sandbox startup failed; prepare the documented local runtime first")
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                # TCP readiness inside the container excludes the entrypoint's temporary server.
                ready = run(["docker", "exec", self.name, "pg_isready", "-h", "127.0.0.1",
                             "-U", "postgres"], timeout=5)
                if ready.returncode == 0:
                    self.initialize_roles()
                    return self
                time.sleep(0.2)
            raise RuntimeError("sandbox readiness timeout")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, exc_type, exc, tb):
        if not self.created:
            return
        # A timed-out remove can have succeeded at the daemon. Check absence
        # before retrying; never delete containers other than this exact name.
        for _ in range(2):
            try:
                result = run(["docker", "rm", "-f", "-v", self.name], timeout=15)
                if result.returncode == 0:
                    self.created = False
                    return
            except (OSError, subprocess.TimeoutExpired):
                pass
            try:
                listing = run(["docker", "ps", "-a", "--filter", "name=^/" + self.name + "$",
                               "--format", "{{.Names}}"], timeout=10)
                if listing.returncode == 0 and not listing.stdout.strip():
                    self.created = False
                    return
            except (OSError, subprocess.TimeoutExpired):
                pass
        # Preserve ownership state so an explicit later cleanup can retry.
        raise RuntimeError("sandbox cleanup could not be confirmed")

    def initialize_roles(self):
        result = self._query("CREATE ROLE sr_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION; "
                             "CREATE ROLE sr_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION; "
                             "REVOKE CREATE ON SCHEMA public FROM PUBLIC; "
                             "REVOKE TEMPORARY ON DATABASE postgres FROM PUBLIC; "
                             "GRANT USAGE, CREATE ON SCHEMA public TO sr_owner; "
                             "GRANT USAGE ON SCHEMA public TO sr_reader; "
                             "GRANT pg_read_all_stats TO sr_owner; "
                             "ALTER DEFAULT PRIVILEGES FOR ROLE sr_owner IN SCHEMA public GRANT SELECT ON TABLES TO sr_reader;",
                             "sr-bootstrap", "postgres")
        if result.returncode:
            raise RuntimeError("sandbox role initialization failed")

    def query(self, sql, application="sr-control"):
        role = "sr_reader" if application in ("sr-workload", "sr-client") else "sr_owner"
        return self._query(sql, application, role)

    def _query(self, sql, application, role):
        return run(["docker", "exec", "-i", "-e", "PGAPPNAME=" + application,
                    "-e", "PGOPTIONS=-c statement_timeout=10000 -c lock_timeout=5000",
                    self.name, "psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
                    "-v", "VERBOSITY=verbose", "-U", role, "-d", "postgres"], sql)

    def value(self, sql):
        result = self.query(sql)
        if result.returncode:
            raise RuntimeError("sandbox evidence query failed: SQLSTATE=" + diagnostic_sqlstate(result))
        return result.stdout.strip()


def findings_for(report, budget):
    findings = []
    before, after = report["before"], report["after"]
    for column in sorted(set(before["columns"]) - set(after["columns"])):
        findings.append({"code": "column_removed", "column": column})
    for key in ("row_count", "id_digest", "payload_digest", "details_count", "details_digest"):
        if before.get(key) != after.get(key):
            findings.append({"code": "data_preservation_changed", "field": key})
    for client, passed in report["clients"].items():
        if not passed:
            findings.append({"code": "client_incompatible", "client": client})
    if report["migration"]["outcome"] != "committed":
        findings.append({"code": "migration_failed"})
    if report["workload"]["errors"]:
        findings.append({"code": "workload_query_failed"})
    if report["workload"]["max_query_ms"] > budget:
        findings.append({"code": "query_latency_budget_exceeded", "budget_ms": budget})
    if not report["workload"]["lock_wait_samples"]:
        findings.append({"code": "lock_contention_not_observed"})
    lock = report.get("lock")
    if lock is not None:
        if (any(lock[key] is None for key in ("hold_lower_ms", "wait_lower_ms", "wait_upper_ms"))
                or lock["hold_lower_ms"] > lock["hold_upper_ms"]
                or lock["wait_lower_ms"] > lock["wait_upper_ms"]):
            findings.append({"code": "lock_measurement_incomplete"})
        elif lock["hold_lower_ms"] > lock["budget_ms"]:
            findings.append({"code": "lock_hold_budget_exceeded"})
        elif lock["hold_upper_ms"] > lock["budget_ms"]:
            findings.append({"code": "lock_hold_budget_uncertain"})
    return findings


def validate_parameters(scenario, budget, rows, worker_count, hold_ms, lock_budget):
    if type(scenario) is not str or scenario not in SCENARIOS:
        raise ValueError("unknown scenario")
    for value, low, high in ((budget, 0, 60000), (rows, 1, 10000),
                             (worker_count, 1, 4), (hold_ms, 500, 3000),
                             (lock_budget, 0, 60000)):
        if type(value) is not int or not low <= value <= high:
            raise ValueError("invalid rehearsal parameter")


def rehearse(scenario, budget, rows=100, worker_count=1, hold_ms=2000, lock_budget=10000):
    validate_parameters(scenario, budget, rows, worker_count, hold_ms, lock_budget)
    with Sandbox() as db:
        db.value(seed_sql(rows))
        return rehearse_in_sandbox(db, scenario, budget, rows, worker_count, hold_ms, lock_budget)


def rehearse_in_sandbox(db, scenario, budget, rows, worker_count, hold_ms, lock_budget, *, telemetry=None):
    """Collect one step against an already seeded, isolated synthetic database."""
    validate_parameters(scenario, budget, rows, worker_count, hold_ms, lock_budget)
    migration, new_query, expected_commit = SCENARIOS[scenario]
    before = json.loads(db.value(SNAPSHOT))
    version = db.value("SHOW server_version;")
    stop = threading.Event()
    baseline = [threading.Event() for _ in range(worker_count)]
    latencies, errors, waits, observer_errors = [], [], [], []
    wait_ages, held_samples = [], []

    def workload(started):
        while not stop.is_set():
            start = time.monotonic()
            try:
                result = db.query(OLD_CLIENT + " SELECT label FROM item_details LIMIT 1;", "sr-workload")
                latencies.append(round((time.monotonic() - start) * 1000, 3))
                if result.returncode:
                    errors.append("query_failed")
                else:
                    started.set()
            except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
                errors.append("execution_failed")
                return
            stop.wait(0.04)

    def observe():
        while not stop.is_set():
            try:
                start = time.monotonic()
                sample = json.loads(db.value(LOCK_SAMPLE))
                end = time.monotonic()
                if sample["wait_ms"] is not None:
                    waits.append(end)
                    wait_ages.append(max(0, sample["wait_ms"]))
                if sample["held"]:
                    held_samples.append((start, end))
            except (RuntimeError, OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired):
                observer_errors.append("sampling_failed")
                return
            stop.wait(0.04)

    workers = [threading.Thread(target=workload, args=(event,)) for event in baseline]
    workers.append(threading.Thread(target=observe))
    workload_start = time.monotonic()
    started_workers = []
    try:
        for worker in workers:
            worker.start()
            started_workers.append(worker)
        deadline = time.monotonic() + 8
        for event in baseline:
            if not event.wait(max(0, deadline - time.monotonic())):
                raise RuntimeError("workload did not establish a successful baseline")
        # Deliberately hold a table lock in the synthetic experiment.
        # A failing SQL statement disconnects psql and PostgreSQL rolls back.
        start = time.monotonic()
        result = db.query("BEGIN; LOCK TABLE items IN ACCESS EXCLUSIVE MODE; "
                          f"SELECT pg_sleep({hold_ms / 1000:.3f}); " + migration + " COMMIT;", "sr-migration")
        elapsed = round((time.monotonic() - start) * 1000, 3)
    finally:
        stop.set()
        join_deadline = time.monotonic() + 25
        for worker in started_workers:
            worker.join(max(0, join_deadline - time.monotonic()))
        if any(worker.is_alive() for worker in started_workers):
            raise RuntimeError("workload shutdown could not be confirmed")
    workload_elapsed = time.monotonic() - workload_start
    if telemetry is not None:
        telemetry.update(query_latency_ms=list(latencies), workload_seconds=workload_elapsed,
                         execution_failures=errors.count("execution_failed"))
    if observer_errors:
        raise RuntimeError("lock sampling failed")
    if "execution_failed" in errors:
        raise RuntimeError("workload execution failed")
    after = json.loads(db.value(SNAPSHOT))
    committed = result.returncode == 0
    if committed != expected_commit:
        raise RuntimeError("unexpected migration outcome: SQLSTATE=" + diagnostic_sqlstate(result))
    if not committed and "22012:" not in result.stderr:
        raise RuntimeError("unexpected rollback error; expected division by zero")
    if not committed and before != after:
        raise RuntimeError("failed migration did not preserve the baseline snapshot")
    report = {
        "scenario": scenario, "postgres_version": version, "image": db.image,
        "fixture": {"rows": rows, "workers": worker_count, "hold_ms": hold_ms,
                    "query_budget_ms": budget, "lock_budget_ms": lock_budget},
        "before": before, "after": after,
        "migration": {"outcome": "committed" if committed else "rolled_back",
                      "elapsed_ms": elapsed, "exit_code": result.returncode,
                      "expected_error_sqlstate": None if committed else "22012"},
        "clients": {"old": db.query(OLD_CLIENT, "sr-client").returncode == 0,
                    "new": db.query(new_query, "sr-client").returncode == 0},
        "lock": {"budget_ms": lock_budget,
                 "hold_lower_ms": math.floor(max(0, (held_samples[-1][0] - held_samples[0][1]) * 1000))
                 if held_samples else None,
                 "hold_upper_ms": math.ceil(elapsed + 1),
                 "wait_lower_ms": math.floor(max(wait_ages)) if wait_ages else None,
                 "wait_upper_ms": math.ceil(max(latencies, default=0) + 1)
                 if wait_ages and "execution_failed" not in errors else None,
                 "held_samples": len(held_samples)},
        "workload": {"queries": len(latencies), "errors": len(errors),
                     "baseline_workers": sum(event.is_set() for event in baseline),
                     "max_query_ms": max(latencies, default=0),
                     "lock_wait_samples": len(waits),
                     "observed_wait_span_ms": round((waits[-1] - waits[0]) * 1000, 3)
                     if waits else None},
    }
    report["findings"] = findings_for(report, budget)
    report["status"] = "findings" if report["findings"] else "ok"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="?", choices=sorted(SCENARIOS))
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--query-budget-ms", type=int)
    args = parser.parse_args()
    if (args.scenario is None) == (args.fixture is None):
        parser.error("choose exactly one scenario or fixture")
    if args.query_budget_ms is not None and (args.fixture or not 0 <= args.query_budget_ms <= 60000):
        parser.error("invalid query budget or fixture override")
    try:
        if args.fixture:
            fixture = load_fixture(args.fixture)
            report = rehearse(fixture["scenario"], fixture["query_budget_ms"],
                              fixture["rows"], fixture["workers"], fixture["hold_ms"],
                              fixture["lock_budget_ms"])
        else:
            report = rehearse(args.scenario, 5000 if args.query_budget_ms is None else args.query_budget_ms)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        # Fixed internal diagnostics only; never echo filenames or user input.
        if type(exc) is RuntimeError:
            print(str(exc), file=sys.stderr)
        else:
            print("rehearsal failed: " + type(exc).__name__, file=sys.stderr)
        print(json.dumps({"status": "execution_error", "findings": []}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(bool(report["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
