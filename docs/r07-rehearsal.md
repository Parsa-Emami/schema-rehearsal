# R07 — Synthetic PostgreSQL rehearsal

This is the first live-engine increment, not a production migration runner.

## Run

On a trusted local Docker host, explicitly acquire the official PostgreSQL 16 image:

```sh
docker pull postgres:16
python3 rehearse.py additive
python3 rehearse.py destructive
python3 rehearse.py rollback
SR_RUN_POSTGRES=1 python3 -m unittest discover -s tests -p 'test_rehearse.py' -v
```

The tag is mutable; the report includes the actual server version, but digest pinning and image vulnerability policy remain release gates. No Python packages, production connection strings, user SQL, or external accounts are required. Use a trusted local Docker daemon and image; Docker access itself is privileged. Containers have no external networking, published ports or host mounts. Data is synthetic and the container is removed on normal or handled failure; abrupt termination or Docker failure may require manual cleanup of the named schema-rehearsal container.

| Scenario | Expected outcome |
| --- | --- |
| additive | Commit, both client probes pass, original data unchanged, observed contention |
| destructive | Commit, payload removed, old client fails |
| rollback | SQLSTATE 22012, transaction rolled back, identical baseline snapshot, new client fails |

The workload begins before the migration. An intentionally held ACCESS EXCLUSIVE lock makes contention observable. The collector samples pg_stat_activity and records waiting samples and their span; it does not measure exact lock hold or wait duration. The maximum query latency includes subprocess and Docker overhead. Migration elapsed time includes the intentional sleep. These synthetic results are not production performance estimates. Data preservation checks cover row count and deterministic digests of the synthetic IDs and payload only, not arbitrary tables, types or constraints. Client compatibility is tested with fixed read queries rather than a real application.

Exit 0 means no findings, 1 means findings, 2 means execution failure or invalid arguments. The budget applies to end-to-end query latency, not exact lock duration. Existing check.py remains unchanged. The live JSON schema is experimental until R08.

## Acceptance and next work

- Unit tests check report findings, Docker isolation arguments and cleanup.
- The required Local tests CI job explicitly runs three live PostgreSQL scenarios.
- No local Docker execution or hosted result is asserted by this document.
- R07 closure still needs exact or bounded lock instrumentation, configurable validated fixtures, broader data and client probes, image provenance and confirmed live CI evidence.
- R08 will formalize versioned inputs and outputs after R07 acceptance.

