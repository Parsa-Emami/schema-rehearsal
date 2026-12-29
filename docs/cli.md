# CLI and local API — contract v1

Use Python 3.11 or newer from a clean checkout. The runtime needs no third-party Python dependencies.

## Unified CLI

```sh
python3 schema_rehearsal.py --version
python3 schema_rehearsal.py upgrade examples/pass.json --mode check --output request.json
python3 schema_rehearsal.py validate request.json
python3 schema_rehearsal.py run request.json --output evidence.json
python3 schema_rehearsal.py schema request
python3 schema_rehearsal.py schema report
```

For a live rehearsal, prepare the local runtime from [R07](r07-rehearsal.md), then:

```sh
python3 schema_rehearsal.py upgrade examples/rehearsal.json --mode rehearse --output live.json
python3 schema_rehearsal.py run live.json --output live-evidence.json
```

The request envelope contains exactly schema_version (integer 1), mode (check or rehearse), and input (the relevant fixture). The [request schema](../schemas/request-v1.json) and [report schema](../schemas/report-v1.json) are JSON Schema Draft 2020-12 documents. The standard-library runtime enforces the subset of keywords actually used by these bundled schemas, with strict Python integer types (JSON decimal forms such as 1.0 are rejected for integer fields). It is not a general-purpose JSON Schema validator. Files are bounded to 2 MiB, depth to 64 and node count to 100000; regular files only, duplicate keys and non-finite JSON constants are rejected, and the normalized live request is limited to 8192 UTF-8 bytes.

Run reports have schema_version, mode, status, findings, evidence and error fields. Offline evidence includes supplied lock timings, not independent measurements. Live evidence includes R07 snapshots, migration outcome, image, compatibility and lock bounds. Errors have no evidence and no raw exceptions or paths. Do not treat offline evidence as proof of provenance.

| Exit | Run status | Meaning |
| --- | --- | --- |
| 0 | ok | Evaluation completed without findings |
| 1 | findings | Evaluation completed with findings |
| 2 | error | Invalid request, execution or export failure |

Error codes: invalid_arguments, input_io, input_too_large, duplicate_key, invalid_json, unsupported_version, invalid_request, execution_failed, export_failed, internal_error. Invalid requests cannot start Docker. Help/version are human-readable; schema/validate/upgrade have command-specific successful JSON rather than report envelopes. The run command always emits the report on stdout, including when findings exist. Output files use an atomic no-overwrite hard link in the destination directory; use a local filesystem supporting hard links and choose a fresh destination. No parent directories are created. Export failure returns exit 2 and an error report. Inspect evidence before sharing: offline findings may contain supplied schema identifiers.

## Reproduce the offline lock limit

A lock that lasts exactly as long as its budget is allowed. One millisecond
more produces a finding. From the repository root, run this example in a
POSIX shell. It uses the additive change from the checked-in v1 request
and writes only to a temporary directory.

```sh
python3 - <<'PYTHON'
import json, subprocess, sys, tempfile
from pathlib import Path

request = json.loads(Path("examples/request-v1.json").read_text(encoding="utf-8"))
request["input"]["lock_budget_ms"] = 200
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "request.json"
    for ms in (200, 201):
        request["input"]["lock_ms"] = ms
        path.write_text(json.dumps(request), encoding="utf-8")
        run = subprocess.run([sys.executable, "schema_rehearsal.py", "run", str(path)],
                             capture_output=True, text=True, timeout=30)
        report = json.loads(run.stdout)
        print(ms, run.returncode, report["status"], [f["code"] for f in report["findings"]])
PYTHON
```

| Supplied lock | CLI exit | Report status | Finding codes |
| --- | --- | --- | --- |
| 200 ms | 0 | `ok` | none |
| 201 ms | 1 | `findings` | `lock_budget_exceeded` |

The second exit belongs to the child CLI. The example prints both results
and finishes normally. Neither input measures a live PostgreSQL lock.

## In-process Python API

```python
from contracts import read_document, upgrade_legacy
from schema_api import run_request, exit_code

request = upgrade_legacy(read_document("examples/pass.json"), "check")
report = run_request(request)
assert exit_code(report) == 0
```

The API is synchronous and local. No HTTP server, credentials or external service are introduced. Callers must supply JSON-compatible values and manage their own process timeout and file destinations.

## Compatibility and upgrades

The original check.py and rehearse.py commands and unversioned fixtures remain available with their original output shapes. The upgrade command wraps a legacy fixture after strict v1 validation; it rejects already-versioned or invalid data rather than silently rewriting it. Some formerly permissive offline inputs are rejected by v1 (e.g. duplicate columns or invalid identifier types). Future incompatible contract changes require a new version and explicit migration; version 1 here is the contract version, not a stable product release.

Run python3 scripts/benchmark.py for the legacy microbenchmark, or python3 benchmark_suite.py run --mode offline for the R12 corpus. See [benchmark methodology](r12-benchmark.md).

Additional commands: see [restricted migration adapter](r10-integrations.md), [evidence integrity](r11-security-review.md), [benchmark suite](r12-benchmark.md), [Python API reference](python-api.md) and [troubleshooting](troubleshooting.md). Legacy offline input now shares strict v1 fixture validation.
