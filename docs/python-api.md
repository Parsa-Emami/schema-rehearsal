# Python API reference

Import from the repository root or a trusted extracted source archive. The API is synchronous, standard-library-only and in-process. It is not an HTTP API or an isolation boundary for hostile Python callers.

| Symbol | Input | Result |
| --- | --- | --- |
| contracts.read_document(path, limit=MAX_INPUT) | Local regular UTF-8 JSON file | Parsed JSON or ContractError |
| contracts.validate_request(document) | Version 1 request | Validated input or ContractError |
| contracts.upgrade_legacy(document, mode) | Legacy fixture, check or rehearse | Validated version 1 envelope |
| contracts.schema(name) | request or report | Bundled schema dictionary |
| contracts.validate_report(report) | Report dictionary | Report or RuntimeError for invalid structure |
| schema_api.run_request(document) | JSON-compatible request dictionary | Version 1 report |
| schema_api.exit_code(report) | Validated report | 0, 1 or 2 |

```python
from contracts import read_document, upgrade_legacy
from schema_api import run_request, exit_code

request = upgrade_legacy(read_document("examples/pass.json"), "check")
report = run_request(request)
assert report["status"] == "ok"
assert exit_code(report) == 0
```

For a finding, use examples/finding.json with mode check; exit_code returns 1. Invalid requests produce an error report before Docker is started. Local filesystem failures in read_document raise ContractError; handle them at the caller boundary. Bundled schemas are trusted resources; a damaged installation is not a supported request error.

The [request schema](../schemas/request-v1.json) and [report schema](../schemas/report-v1.json) are authoritative for structure. Offline lock values are supplied evidence, not measured values. A report passing structural validation is not authenticated. Contract version 1 does not imply product version 1.0.

Do not use internal Sandbox, rehearse_in_sandbox or migration_adapter.run_plan as public remote interfaces. These helpers assume trusted local callers. Do not send arbitrary SQL, credentials or real database snapshots. See [security model](threat-model.md) and [CLI reference](cli.md).
