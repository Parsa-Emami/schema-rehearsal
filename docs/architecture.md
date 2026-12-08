# Architecture

The CLI parses one local JSON document and delegates to a deterministic project-specific evaluator. Findings are serialized as structured JSON on stdout. Exit status allows local scripts and CI to distinguish pass, findings and invalid input.

The repository uses synthetic fixtures at two boundaries. Unit tests call the evaluator, while process tests run the checked-in CLI. No product server or cloud service is required for these paths.

The implemented runtime is Python standard library, PostgreSQL in Docker for live experiments, and static HTML/CSS/JavaScript for the workspace. Java, Spring Boot, Testcontainers and OpenTelemetry remain proposals. [ADR 0001](adr/0001-local-evidence.md) records the offline boundary for the proof of concept.

The experimental R07 adapter uses an explicitly acquired PostgreSQL image, a network-isolated disposable container and fixed synthetic SQL through psql. See [R07 rehearsal](r07-rehearsal.md) for measurement limitations and pending acceptance. The offline evaluator remains independent.

R08 adds a local contract boundary through contracts.py, schema_api.py and schema_rehearsal.py. The bundled request/report schemas define version 1; both legacy entry points remain independent. No network API is introduced.

R09 adds an optional static workspace under docs/workspace, with embedded v1 schemas verified against canonical contracts, local import and request export. It has no network execution endpoint. See [R09](r09-workspace.md) for pilot and security boundaries.

R10 adds migration_adapter.py as a restricted import boundary. It maps supported file contents to internal SQL scenarios and reuses the R07 evidence collector against one disposable database. The R08 report contract remains unchanged; see [R10](r10-integrations.md).

R12 adds benchmark_suite.py and opt-in workload telemetry to the internal rehearsal collector. The v1 report schema and existing entry points remain unchanged. See [R12 benchmark methodology](r12-benchmark.md) for measurement and regression boundaries.

R11 separates the bootstrap superuser, migration owner and reader and bounds input and execution. R13 checks the packaged product from a fresh consumer directory. [ADR 0002](adr/0002-local-contract-and-isolation.md) records the current local contract and isolation decision.
