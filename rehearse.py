"""Opt-in, synthetic-only PostgreSQL rehearsal in a disposable Docker container."""
import argparse
import json
import subprocess
import threading
import time
import uuid

IMAGE = "postgres:16"
SCENARIOS = {
    "additive": ("ALTER TABLE items ADD COLUMN note text;", "SELECT note FROM items LIMIT 1;", True),
    "destructive": ("ALTER TABLE items DROP COLUMN payload;", "SELECT id FROM items LIMIT 1;", True),
    "rollback": ("ALTER TABLE items ADD COLUMN note text; SELECT 1/0;", "SELECT note FROM items LIMIT 1;", False),
}
OLD_CLIENT = "SELECT id, payload FROM items LIMIT 1;"
SEED = "CREATE TABLE items (id integer PRIMARY KEY, payload text NOT NULL); INSERT INTO items SELECT n, 'synthetic-' || n FROM generate_series(1, 100) AS n;"
SNAPSHOT = """
SELECT json_build_object(
 'columns', (SELECT json_agg(column_name ORDER BY ordinal_position) FROM information_schema.columns
             WHERE table_schema='public' AND table_name='items'),
 'row_count', (SELECT count(*) FROM items),
 'id_digest', (SELECT md5(string_agg(id::text, ',' ORDER BY id)) FROM items),
 'payload_digest', (SELECT md5(string_agg(to_jsonb(i)->>'payload', ',' ORDER BY id)) FROM items i)
);
"""
WAIT_SAMPLE = "SELECT count(*) FROM pg_stat_activity WHERE application_name='sr-workload' AND wait_event_type='Lock';"


def run(args, sql=None, timeout=20):
    return subprocess.run(args, input=sql, text=True, capture_output=True,
                          timeout=timeout, check=False)


class Sandbox:
    def __init__(self):
        self.name = "schema-rehearsal-" + uuid.uuid4().hex
        self.created = False

    def __enter__(self):
        # No published ports, host mounts, host database URL or credentials.
        self.created = True
        try:
            result = run(["docker", "run", "--pull=never", "--detach", "--rm",
                          "--name", self.name, "--network", "none",
                          "--memory", "512m", "--cpus", "1", "--pids-limit", "128",
                          "--env", "POSTGRES_HOST_AUTH_METHOD=trust", IMAGE], timeout=30)
            if result.returncode:
                raise RuntimeError("sandbox startup failed; pull the documented image first")
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                # TCP readiness inside the container excludes the entrypoint's temporary server.
                ready = run(["docker", "exec", self.name, "pg_isready", "-h", "127.0.0.1",
                             "-U", "postgres"], timeout=5)
                if ready.returncode == 0:
                    return self
                time.sleep(0.2)
            raise RuntimeError("sandbox readiness timeout")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, exc_type, exc, tb):
        if self.created:
            try:
                result = run(["docker", "rm", "-f", "-v", self.name], timeout=15)
                if result.returncode:
                    # --rm may already have removed it; confirm absence without relying on stderr.
                    listing = run(["docker", "ps", "-a", "--filter", "name=^/" + self.name + "$",
                                   "--format", "{{.Names}}"], timeout=10)
                    if listing.returncode or listing.stdout.strip():
                        raise RuntimeError("sandbox cleanup could not be confirmed")
            finally:
                self.created = False

    def query(self, sql, application="sr-control"):
        return run(["docker", "exec", "-i", "-e", "PGAPPNAME=" + application,
                    "-e", "PGOPTIONS=-c statement_timeout=10000 -c lock_timeout=5000",
                    self.name, "psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
                    "-v", "VERBOSITY=verbose", "-U", "postgres", "-d", "postgres"], sql)

    def value(self, sql):
        result = self.query(sql)
        if result.returncode:
            raise RuntimeError("sandbox evidence query failed")
        return result.stdout.strip()


def findings_for(report, budget):
    findings = []
    before, after = report["before"], report["after"]
    for column in sorted(set(before["columns"]) - set(after["columns"])):
        findings.append({"code": "column_removed", "column": column})
    for key in ("row_count", "id_digest", "payload_digest"):
        if before[key] != after[key]:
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
    return findings


def rehearse(scenario, budget):
    migration, new_query, expected_commit = SCENARIOS[scenario]
    with Sandbox() as db:
        db.value(SEED)
        before = json.loads(db.value(SNAPSHOT))
        version = db.value("SHOW server_version;")
        stop, started = threading.Event(), threading.Event()
        latencies, errors, waits, observer_errors = [], [], [], []

        def workload():
            while not stop.is_set():
                start = time.monotonic()
                try:
                    result = db.query(OLD_CLIENT, "sr-workload")
                    latencies.append(round((time.monotonic() - start) * 1000, 3))
                    if result.returncode:
                        errors.append("query_failed")
                    else:
                        started.set()
                except (OSError, subprocess.TimeoutExpired):
                    errors.append("execution_failed")
                    return
                stop.wait(0.04)

        def observe():
            while not stop.is_set():
                try:
                    if int(db.value(WAIT_SAMPLE)):
                        waits.append(time.monotonic())
                except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
                    observer_errors.append("sampling_failed")
                    return
                stop.wait(0.04)

        workers = [threading.Thread(target=workload), threading.Thread(target=observe)]
        for worker in workers:
            worker.start()
        try:
            if not started.wait(8):
                raise RuntimeError("workload did not establish a successful baseline")
            # Deliberately hold a table lock in the synthetic experiment.
            # A failing SQL statement disconnects psql and PostgreSQL rolls back.
            start = time.monotonic()
            result = db.query("BEGIN; LOCK TABLE items IN ACCESS EXCLUSIVE MODE; "
                              "SELECT pg_sleep(2); " + migration + " COMMIT;", "sr-migration")
            elapsed = round((time.monotonic() - start) * 1000, 3)
        finally:
            stop.set()
            for worker in workers:
                worker.join()
        if observer_errors:
            raise RuntimeError("lock sampling failed")
        after = json.loads(db.value(SNAPSHOT))
        committed = result.returncode == 0
        if committed != expected_commit:
            raise RuntimeError("unexpected migration outcome")
        if not committed and "22012:" not in result.stderr:
            raise RuntimeError("unexpected rollback error; expected division by zero")
        if not committed and before != after:
            raise RuntimeError("failed migration did not preserve the baseline snapshot")
        report = {
            "scenario": scenario, "postgres_version": version,
            "before": before, "after": after,
            "migration": {"outcome": "committed" if committed else "rolled_back",
                          "elapsed_ms": elapsed, "exit_code": result.returncode,
                          "expected_error_sqlstate": None if committed else "22012"},
            "clients": {"old": db.query(OLD_CLIENT).returncode == 0,
                        "new": db.query(new_query).returncode == 0},
            "workload": {"queries": len(latencies), "errors": len(errors),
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
    parser.add_argument("scenario", choices=sorted(SCENARIOS))
    parser.add_argument("--query-budget-ms", type=int, default=5000)
    args = parser.parse_args()
    if args.query_budget_ms < 0:
        parser.error("query budget must be non-negative")
    try:
        report = rehearse(args.scenario, args.query_budget_ms)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired):
        print(json.dumps({"status": "execution_error", "findings": []}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(bool(report["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
