"""Compare only checked-in synthetic operations with a real Flyway installation."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from migration_adapter import discover, validate_plan
from rehearse import seed_sql

EXPECTED = {
    "pass": (["additive", "index"], "id,payload,note", "1", "false", "true"),
    "finding": (["destructive", "additive"], "id,note", "0", "false", "false"),
    "rollback": (["index", "rollback"], "id,payload", "1", "true", "true"),
}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def jars(work, offline):
    lock = json.loads((HERE / "flyway-lock.json").read_text())
    require(len(lock) == 8, "unexpected reference lock")
    queries = []
    for row in lock:
        group, name, version = (row[k] for k in ("group", "artifact", "version"))
        require(all(re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", v)
                    for v in (group, name, version)), "bad Maven coordinate")
        queries.append({"package": {"ecosystem": "Maven", "name": f"{group}:{name}"}, "version": version})
    if not offline:
        request = urllib.request.Request("https://api.osv.dev/v1/querybatch",
                                         data=json.dumps({"queries": queries}).encode(),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=45) as response:
            results = json.load(response)["results"]
        require(isinstance(results, list) and len(results) == len(queries), "incomplete advisory response")
        for query, result in zip(queries, results, strict=True):
            require(result in ({}, {"vulns": []}), f"advisory or incomplete coverage for {query}: {result}")
        print("OSV checked all eight test dependencies", flush=True)
    paths = []
    for row in lock:
        group, name, version = (row[k] for k in ("group", "artifact", "version"))
        file = f"{name}-{version}.jar"
        key = f"{group.replace('.', '/')}/{name}/{version}/{file}"
        if offline:
            data = (Path.home() / ".m2/repository" / key).read_bytes()
        else:
            with urllib.request.urlopen("https://repo.maven.apache.org/maven2/" + key, timeout=45) as src:
                data = src.read(16*1024*1024)
        require(hashlib.sha256(data).hexdigest() == row["sha256"], f"lock mismatch for {name}")
        (work / file).write_bytes(data)
        paths.append(file)
    return os.pathsep.join(paths)


def migrations(work):
    expected = {}
    for case, (scenarios, columns, index, failed, old_client) in EXPECTED.items():
        source = ROOT / "examples" / "migrations" / case
        plan = discover(source)
        validate_plan(plan)
        entries = plan["migrations"]
        require([m["scenario"] for m in entries] == scenarios, "reference plan drift")
        (work / case).mkdir()
        for entry in entries:
            data = (source / entry["filename"]).read_bytes()
            require(hashlib.sha256(data).hexdigest() == entry["sha256"], "changed SQL input")
            (work / case / entry["filename"]).write_bytes(data)
        history = entries[:1] if failed == "true" else entries
        expected[case] = [",".join(e["filename"] for e in history), columns, index, failed, old_client]
    return expected


def compare(work, offline):
    cp = jars(work, offline)
    env = {"PATH": os.environ["PATH"], "HOME": str(work), "LC_ALL": "C"}
    def run(*args):
        return subprocess.run(args, cwd=work, check=True, env=env, text=True, stdout=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, timeout=120).stdout
    expected = migrations(work)
    (work / "seed.sql").write_text(seed_sql(100))
    (work / "password").write_text(secrets.token_hex(24)+"\n")
    run("javac", "-proc:none", "-cp", cp, "-d", ".", str(HERE / "Reference.java"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    run("initdb", "-D", "data", "-U", "postgres", "--pwfile=password", "-A", "scram-sha-256",
        "--no-locale", "-E", "UTF8")
    try:
        opts = f"-h 127.0.0.1 -p {port} -c unix_socket_directories=''"
        run("pg_ctl", "-D", "data", "-l", "postgres.log", "-o", opts, "-w", "start")
        output = run("java", "-cp", "."+os.pathsep+cp, "Reference", str(port))
        rows = [line.split()[1:] for line in output.splitlines() if line.startswith("RESULT ")]
        require(len(rows) == 3 and {r[0]: r[1:] for r in rows} == expected, f"Flyway mismatch: {rows}")
        return {"postgres": run("postgres", "--version").strip(), "native_results": rows,
                "fresh_advisory_check": not offline, "execution": "synthetic_local_only"}
    finally:
        if (work / "data/postmaster.pid").exists():
            run("pg_ctl", "-D", "data", "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    if os.geteuid() == 0 or sys.argv[1:] not in ([], ["--offline"]):
        raise SystemExit("run as unprivileged user, optional --offline for preinstalled jars")
    with tempfile.TemporaryDirectory(prefix="schema-reference-") as directory:
        answer = compare(Path(directory), bool(sys.argv[1:]))
    require(not Path(directory).exists(), "cleanup incomplete")
    print(json.dumps(answer | {"cleanup": True}, sort_keys=True))
