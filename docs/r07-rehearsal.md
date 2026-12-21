# R07 — Synthetic PostgreSQL rehearsal

Experimental live engine for disposable synthetic data, not a production migration runner.

## Run

On a trusted local Linux Docker host, prepare the reviewed non-root runtime. The script pulls the pinned PostgreSQL Alpine build base and builds a local derivative without gosu.

```sh
python3 scripts/prepare_runtime.py
python3 rehearse.py additive
python3 rehearse.py --fixture examples/rehearsal.json
SR_RUN_POSTGRES=1 python3 -m unittest discover -s tests -p 'test_rehearse.py' -v
```

The prepared runtime is built from the digest-pinned Alpine base; execution uses its immutable local Docker image ID, not the base or a mutable tag. See [R15-CLOSURE-03](r15-closure-03.md). Full promoted runtime acceptance is pending; earlier R07 measurements refer to the old image. The report includes the image digest and server version. Independent image vulnerability review and signature verification remain release gates. No Python packages, production connection strings, arbitrary user SQL or external accounts are required. Use a trusted local Docker daemon; Docker access itself is privileged. Containers have no external networking, published ports or host mounts. Abrupt termination or Docker failure may require manual cleanup.

| Scenario | Expected outcome |
| --- | --- |
| additive | Commit, both client probes pass, original data unchanged |
| destructive | Commit, payload removed, old client fails |
| rollback | SQLSTATE 22012, transaction rolled back, identical baseline snapshot |
| index | Commit, new index recorded in snapshot |
| foreign-key | Commit, new foreign key recorded |
| constraint | Commit, new CHECK constraint recorded |
| data-change | Commit, details digest changes and finding emitted |

## Fixture

A local UTF-8 JSON object, maximum 8192 bytes, must have exactly six fields. Unknown, duplicate and out-of-range fields are rejected before starting Docker.

| Field | Allowed values |
| --- | --- |
| scenario | One of the seven names above |
| rows | Integer 1–10000 |
| workers | Integer 1–4 |
| hold_ms | Integer 500–3000 |
| query_budget_ms | Integer 0–60000 |
| lock_budget_ms | Integer 0–60000 |

The workload starts before the migration, which deliberately holds an ACCESS EXCLUSIVE lock on items. The sampler inspects pg_locks for the migration lock and waiting workload sessions. The hold lower bound uses the interval between conservative sample boundaries; the upper bound uses the full client-observed migration duration. Wait lower bound uses the largest observed pg_locks.waitstart age; the upper bound uses the maximum measured workload invocation duration. These are experiment-level bounds, not exact per-request lock timing. They assume ordinary clock behavior and successful sampling. The upper bounds include subprocess overhead; a straddled hold budget emits an uncertainty finding rather than a pass. Missing measurements emit findings.

Snapshots include two synthetic tables, counts, original ID/payload digests, details digest, indexes and constraints. Client probes remain fixed read queries, not real applications. The deliberately injected lock and synthetic workload are not production performance estimates. Arbitrary migrations, arbitrary schema snapshots, write-client compatibility and production connections are out of scope.

Exit 0 means no findings, 1 means findings, 2 means execution failure or invalid arguments. The legacy entry points remain available; R08 provides the versioned CLI/API and R11 adds strict input validation.

## Acceptance

The previous R07 CI run passed all three live scenarios and supply-chain checks; its whitespace check failed on an extra blank line in this document. R07B removes that line, pins the image and extends the mandatory acceptance suite. [R07B hosted tests passed](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/47993254243). Image security review and broader independent acceptance remain R11/R13 release gates.

## Runtime update on 2026-12-21

The [R18 scan](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/50766011605/job/156656790877) rejected the old executable filesystem. Alpine's [3.25 security database](https://secdb.alpinelinux.org/v3.25/main.json) lists fixes for CVE-2026-124747 in BusyBox 1.38.0-r12 and CVE-2026-137717 in Kerberos 1.22.4-r0. The recipe pins the retrieved BusyBox family 1.38.0-r13 (GPL-2.0-only) and krb5-libs 1.22.5-r0 (MIT) for x86_64 and aarch64. See the [Alpine package sources](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.25-stable/main).

Use BuildKit with Dockerfile 1.6 or newer. Preparation needs the official base and Alpine CDN. Fetches are digest-pinned, and installation uses the base's APK trust store and no network. Only the matching architecture is installed. A missing or altered input stops preparation. Refresh pins through a reviewed change if the mirror rotates packages. Rebuild before running. The recipe digest changes the local identity and SBOM. CI scans the prepared filesystem on its native platform. Other architectures and inherited layers need separate review.
