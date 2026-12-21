"""R13 black-box acceptance against a freshly built source archive."""
import argparse
import hashlib
import json
import os
import platform
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SBOM_SERIAL = runpy.run_path(str(ROOT / "scripts/release.py"))["sbom_serial"]
TAG = "v0.0.0"
PREFIX = "schema-rehearsal-" + TAG
REQUIRED = ("schema_rehearsal.py", "check.py", "rehearse.py", "migration_adapter.py",
            "evidence_integrity.py", "benchmark_suite.py", "schemas/request-v1.json",
            "schemas/report-v1.json", "docs/workspace/index.html", "LICENSE", "README.md", "runtime_image.py",
            "scripts/prepare_runtime.py", "containers/postgres-candidate/Dockerfile")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def clean_env():
    return {key: value for key, value in os.environ.items()
            if not key.upper().startswith("PYTHON")}


def execute(args, cwd, expected=0, timeout=150):
    start = time.monotonic()
    process = subprocess.run(args, cwd=cwd, env=clean_env(), capture_output=True,
                             text=True, encoding="utf-8", timeout=timeout)
    require(process.returncode == expected,
            "unexpected exit from " + Path(args[1]).name + ": " + str(process.returncode))
    return process.stdout, round((time.monotonic() - start) * 1000, 3)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_artifacts(directory, tag=TAG):
    archive = directory / ("schema-rehearsal-" + tag + ".tar.gz")
    sbom = directory / "sbom.cdx.json"
    expected = {archive.name: sha(archive), sbom.name: sha(sbom)}
    actual = {}
    for line in (directory / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9.\-]+)", line)
        require(match is not None, "invalid checksum record")
        digest, name = match.groups()
        require(name not in actual, "duplicate checksum record")
        actual[name] = digest
    require(actual == expected, "archive or SBOM checksum mismatch")
    bom = json.loads(sbom.read_text(encoding="utf-8"))
    require(bom["bomFormat"] == "CycloneDX" and bom["specVersion"] == "1.6",
            "unexpected SBOM format")
    require(bom.get("serialNumber") == SBOM_SERIAL(bom, expected[archive.name]),
            "missing or inconsistent SBOM serial number")
    require(bom["metadata"]["component"]["version"] == tag[1:], "SBOM version mismatch")
    require(any(c["type"] == "container" and re.fullmatch(r"sha256:[0-9a-f]{64}", c["version"])
                for c in bom["components"]), "missing pinned image inventory")
    return archive, expected


def extract_archive(archive, destination, prefix=PREFIX):
    # Do not trust archive paths, links or device entries.
    seen = set()
    total = 0
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and path.parts and path.parts[0] == prefix
                    and ".." not in path.parts and "\\" not in member.name
                    and ":" not in member.name, "unsafe archive path")
            key = str(path).casefold()
            require(key not in seen, "duplicate archive path")
            seen.add(key)
            require(len(seen) <= 2000, "archive entry limit exceeded")
            require(member.isdir() or member.isfile(), "unsupported archive entry")
            target = destination.joinpath(*path.parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                total += member.size
                require(total <= 32 * 1024 * 1024, "archive size limit exceeded")
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, target.open("xb") as output:
                    output.write(source.read(member.size))
    root = destination / prefix
    for name in REQUIRED:
        require((root / name).is_file(), "missing archive member: " + name)
    require(not (root / ".git").exists(), "unexpected Git metadata")
    return root


def accept(root, work, live):
    checks = []

    def call(name, script, *args, expected=0):
        stdout, elapsed = execute([sys.executable, "-B", str(root / script), *map(str, args)],
                                  work, expected)
        value = json.loads(stdout)
        checks.append({"id": name, "exit": expected, "elapsed_ms": elapsed})
        return value

    examples = root / "examples"
    passed = call("offline-pass", "check.py", examples / "pass.json")
    require(passed["status"] == "ok", "legacy pass mismatch")
    finding = call("offline-findings", "check.py", examples / "finding.json", expected=1)
    require(finding["status"] == "findings" and finding["findings"], "legacy finding mismatch")
    request = work / "request.json"
    call("legacy-upgrade", "schema_rehearsal.py", "upgrade", examples / "finding.json",
         "--mode", "check", "--output", request)
    require(call("request-validation", "schema_rehearsal.py", "validate", request)["status"] == "valid",
            "request not validated")
    report = work / "evidence.json"
    result = call("versioned-findings", "schema_rehearsal.py", "run", request,
                  "--output", report, expected=1)
    require(result["findings"] == finding["findings"] and json.loads(report.read_text()) == result,
            "legacy/report mismatch")
    original = sha(report)
    call("no-overwrite", "schema_rehearsal.py", "run", request, "--output", report, expected=2)
    require(sha(report) == original, "existing evidence changed")
    call("digest-match", "evidence_integrity.py", report, "--expect", original)
    report.write_bytes(report.read_bytes() + b" ")
    call("digest-mismatch", "evidence_integrity.py", report, "--expect", original, expected=1)
    invalid = work / "invalid.json"
    invalid.write_text('{"schema_version":1,"schema_version":2}', encoding="utf-8")
    error = call("invalid-input", "schema_rehearsal.py", "run", invalid, expected=2)
    require(error["error"]["code"] == "duplicate_key", "invalid input not rejected")
    call("recovery", "schema_rehearsal.py", "run", examples / "request-v1.json")
    bench = call("benchmark-smoke", "benchmark_suite.py", "run", "--mode", "offline",
                 "--smoke", "--iterations", "2")
    require(len(bench["cases"]) == 3 and bench["smoke"], "benchmark corpus missing")
    if live:
        for scenario, expected in (("additive", 0), ("destructive", 1), ("rollback", 1)):
            raw = json.loads((examples / "rehearsal.json").read_text())
            raw.update(scenario=scenario, workers=1)
            fixture = work / (scenario + ".json")
            fixture.write_text(json.dumps(raw), encoding="utf-8")
            upgraded = work / (scenario + "-v1.json")
            call(scenario + "-upgrade", "schema_rehearsal.py", "upgrade", fixture,
                 "--mode", "rehearse", "--output", upgraded)
            output = call(scenario + "-live", "schema_rehearsal.py", "run", upgraded, expected=expected)
            evidence = output["evidence"]
            require(evidence["workload"]["lock_wait_samples"] > 0, "lock evidence missing")
            if scenario == "additive":
                require(output["status"] == "ok" and evidence["clients"] == {"old": True, "new": True},
                        "additive compatibility failed")
            elif scenario == "destructive":
                require(not evidence["clients"]["old"] and
                        "column_removed" in {f["code"] for f in output["findings"]}, "destructive evidence missing")
            else:
                require(evidence["before"] == evidence["after"] and
                        evidence["migration"]["outcome"] == "rolled_back", "rollback failed")
        plan = work / "plan.json"
        directory = examples / "migrations/pass"
        call("adapter-plan", "migration_adapter.py", "plan", directory, "--output", plan)
        result = call("adapter-run", "migration_adapter.py", "run", directory, "--expect", plan)
        require(len(result["steps"]) == 2 and result["status"] == "ok", "adapter acceptance failed")
        require(result["steps"][0]["report"]["evidence"]["after"] ==
                result["steps"][1]["report"]["evidence"]["before"], "cumulative state mismatch")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="sr-r13-") as tmp:
            base = Path(tmp)
            artifacts = base / "artifacts"
            execute([sys.executable, "-B", str(ROOT / "scripts/release.py"), TAG,
                     "--output-dir", str(artifacts)], ROOT)
            archive, hashes = verify_artifacts(artifacts)
            root = extract_archive(archive, base / "extract")
            work = base / "consumer"
            work.mkdir()
            checks = accept(root, work, args.live)
            source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
            result = {"acceptance_version": 1, "status": "ok", "source_commit": source,
                      "scope": "archive-live" if args.live else "archive-offline",
                      "environment": {"platform": platform.system(), "python": platform.python_version()},
                      "artifact_sha256": hashes, "checks": checks, "independent_human_review": False}
            print(json.dumps(result, sort_keys=True))
            return 0
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError, tarfile.TarError) as exc:
        # Do not echo subprocess output or paths.
        print(json.dumps({"acceptance_version": 1, "status": "error",
                          "error": str(exc) if type(exc) is RuntimeError else "acceptance_failed"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
