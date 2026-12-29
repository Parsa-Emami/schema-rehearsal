# R10 — Restricted migration integrations

## Flyway-style SQL import

The first adapter recognizes a deliberately small subset of Flyway's versioned SQL file convention. See the [Redgate versioned migration documentation](https://documentation.red-gate.com/fd/versioned-migrations-273973333.html). This adapter is not Flyway itself: it does not invoke Flyway, interpret its schema history, reproduce its checksum algorithm, or implement full SQL, repeatable, undo, decimal-version or placeholder semantics.

Use Linux or a POSIX host supporting directory file descriptors and no-follow open flags, Python 3.11+, a trusted local Docker daemon and the digest-pinned PostgreSQL image documented in [R07](r07-rehearsal.md).

```sh
python3 migration_adapter.py plan examples/migrations/pass --output plan.json
# Inspect plan.json before proceeding.
python3 migration_adapter.py run examples/migrations/pass --expect plan.json --output integration.json
```

The plan operation needs no Docker. The run operation rediscovers every migration and requires an exact match to the reviewed plan. SHA-256 covers the raw file bytes, including whitespace, and is not a signature. Use a fresh output file; existing files are not overwritten.

### Supported boundary

- Flat directory of 1–8 regular UTF-8 files, each at most 4096 bytes.
- Names V followed by a positive integer version (up to nine digits), double underscore, ASCII description, and .sql. Leading zeros normalize to the same integer version; duplicate versions are rejected.
- Each file, after trimming outer whitespace, must equal one of the seven internal R07 SQL constants. No arbitrary SQL or psql meta-commands are forwarded.
- No symbolic links or non-regular files. Use a trusted parent path and filesystem; the directory descriptor anchors file reads, but hard links and concurrent edits are not an authenticity guarantee.
- Fixed synthetic baseline: 100 rows per table, one concurrent worker, 2000 ms artificial hold, 10000 ms query and lock budgets.
- Steps execute in numeric order in the same disposable, network-isolated PostgreSQL container. Each step records a separate validated R08 report and uses the preceding committed state as its baseline.
- Execution stops at the first finding or execution failure. No production connection or deployment is possible through this adapter.

## Reports and CI integration

The integration envelope is separate from the unchanged v1 request/report contracts. A plan contains integration_version (1), adapter (flyway-style-sql), fixture and migrations (version, filename, SHA-256, bytes, scenario). A run contains integration_version, adapter, status, plan, steps and error. Each completed step contains its version, SHA-256 and a validated v1 report. The report can contain findings even after a successful SQL commit; a failing transaction does not undo previous committed steps within the sandbox. The sandbox is discarded after the experiment.

| Exit | Meaning |
| --- | --- |
| 0 | Plan created or every step completed without findings |
| 1 | A step produced findings; subsequent steps not executed |
| 2 | Invalid inputs, plan drift, export or execution failure |

CI can use the same commands after acquiring the pinned image. Store the reviewed plan in version control outside the migration directory. Use the exit code as a gate, retain the report as a controlled artifact, and inspect findings. A successful plan alone is not acceptance. The current workspace imports individual v1 step reports, not the integration envelope.

The required CI suite covers numeric ordering, raw checksums, unsupported input, symlink/FIFO rejection, drift rejection before execution, cumulative success, fail-stop behavior and rollback preserving earlier commits. Final hosted R10 acceptance is pending.

## Compatibility status

| Tool / format | Status |
| --- | --- |
| Flyway-style integer-versioned SQL | Restricted native adapter implemented |
| Flyway runtime / history | Separate reference test only |
| Liquibase changelog | Not integrated |
| Atlas migration directories | Not integrated |
| Arbitrary PostgreSQL SQL | Not supported |

These boundaries are deliberate until R11 security review and R02/R03 comparison and discovery establish the next useful integration. A full Flyway or Liquibase runtime adapter requires separate dependency, image and execution acceptance.

## Reproduce the native comparison

The optional [reference job](../.github/workflows/native-reference.yml)
uses Flyway Community 11.7.2 and PostgreSQL in an isolated loopback lab.
On a disposable Linux host with JDK 21 and PostgreSQL server tools on PATH,
run `python3 -B tests/reference/compare_native.py` as an unprivileged user.
The script accepts no database URL, migration path or credentials. It
validates the three checked-in plans, copies only the verified SQL files,
generates a temporary password and destroys the test cluster after use.
It requires outbound HTTPS to Maven Central and OSV. The job has read-only
permissions, no paid provider, and no external database. The optional
`--offline` mode requires the same locked jars in the local Maven cache
and explicitly reports no fresh advisory check.

| Fixture | Flyway history and database assertions | Rehearsal contract |
| --- | --- | --- |
| pass | Two successful SQL steps, note column and payload index, old query succeeds | Both steps pass |
| finding | Both DDL statements commit, payload is absent, SQLSTATE 42703 for the old query | A compatibility finding stops the plan after the first step |
| rollback | Division by zero produces SQLSTATE 22012. Only the first SQL step persists and the index survives | Prior commit survives the second step's rollback |

The version-zero baseline records the seeded schema. It is excluded from
the SQL history count. The [installed reference](../tests/reference/Reference.java)
uses the actual migration library. The production adapter continues to use
the bounded native Python implementation and the regular CI suite tests
its own live behavior. Neither reference parity nor a successful Flyway
migration certifies application compatibility.

The [test lock](../tests/reference/flyway-lock.json) pins eight jars and their
licenses. Flyway and Jackson use Apache-2.0, the PostgreSQL JDBC driver uses
BSD-2-Clause. Preserve the embedded license and attribution files, including
the JDBC authentication libraries and Jackson number parsers. The test
downloads and hashes the jars in a temporary directory. No jar is shipped
in the source release. The CI advisory query covers the eight coordinates,
not every embedded library, the OS or the PostgreSQL distribution.

The [first hosted comparison](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/52517444123/job/162478112372)
ran with JDK 21 and PostgreSQL 16.16. All three cases matched the table,
the OSV query checked all eight coordinates, and the temporary cluster was
removed. This evidence covers that specific revision and reference set.
