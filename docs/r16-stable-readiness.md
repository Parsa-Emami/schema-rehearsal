# R16 — Stable release and local operational readiness

**Status: implementation candidate, not a stable release.** R15 automation was merged as [efa7287](https://github.com/Parsa-Emami/schema-rehearsal/commit/efa7287a118358fc3ee9199c56bf5e5dd6cbcece); [main CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48020661462), CodeQL and Scorecard passed for that revision. No public beta or stable publication is inferred. New R16 CI must pass independently.

## Scope and architecture review

The supported design is a local Python standard-library evaluator, synchronous CLI/API, isolated synthetic PostgreSQL runner, restricted Flyway-style adapter, evidence explorer and benchmark harness. No arbitrary SQL, production database connection, native migration-tool runtime, hosted API, production-grade migration orchestrator, or security certification is offered. The static UI remains experimental pending pilot review.

| Boundary | R16 engineering control | Residual risk |
| --- | --- | --- |
| Untrusted fixture to API | Bounded JSON, frozen v1 schema, golden request/report tests | Structural validation is not authenticity |
| Host to Docker | Exact local image identity, no network, non-root, dropped capabilities, bounded tmpfs/CPU/memory/PIDs | Trusted daemon; shared kernel; inherited OCI layers |
| Container ownership | Exact UUID name, bounded removal retries and absence checks | Daemon outages or abrupt process death can leave resources; no host-wide cleanup |
| Workload execution | Stop event, partial startup cleanup, shared join deadline, fail closed on execution/sampling failure | Uninterruptible system calls and host outages cannot be guaranteed recoverable |
| Report export | Atomic new-file publication, no overwrite, SHA-256 evidence checks | Filesystem semantics and external backups remain user's responsibility |
| Supply chain | Pinned base/actions, image-ID-bound scan, full source SBOM validation; malformed scan rejection | Independent provenance and image package inventory review still needed |
| Distribution | Signed draft-only beta workflow, stable-shaped archive acceptance | Actual stable signing and publication not yet enabled |

## Compatibility contract

Request and report v1 schemas are frozen at the R15 main revision by Git blob identity tests (change detection, not signature verification). Golden offline API/CLI and browser tests assert exact findings and exit behavior, and the v1 validator accepts previous registry-digest reports and new local-image-ID reports. Earlier readers that predate local image IDs may reject the newer form. Do not change a frozen schema or remove public CLI behavior without an explicit compatibility ADR, new version if incompatible, updated fixtures and documented migration. The public boundary is the v1 JSON contract and documented local CLI/API, not private helpers or experimental benchmark/adapter formats.

| Environment | Intended scope | Evidence boundary |
| --- | --- | --- |
| Python 3.11+ on Linux | Offline CLI/API; live with trusted Linux Docker | CI tests runner Python, not every minor version |
| Windows/macOS | Offline CLI/API and archive | Live Docker not certified; POSIX-only restricted adapter not promised |
| Linux amd64 Docker | Prepared synthetic PostgreSQL runtime | CI scan/build/live checks apply to exact observed image and host |
| Current Chromium | Static workspace | Automated browser test; independent accessibility and pilot pending |
| Other architectures, browsers, filesystems | Best effort only | Not a supported stable claim until tested |

## Reliability and performance acceptance

```sh
python3 scripts/prepare_runtime.py
SR_RUN_POSTGRES=1 python3 -m unittest discover -s tests -v
python3 scripts/reliability_suite.py --cycles 14
```

The bounded cycle suite (7–30 cycles, default 14) exercises all seven scenarios, one to four workload workers, 100/1000 synthetic rows, rollback snapshot equality and exact owned-container absence. It checks a four-minute between-cycle budget; individual subprocesses have their own timeouts. This is repeated-cycle testing, not a 24-hour soak or availability SLA. Fault tests cover cleanup timeout, retry and unconfirmed ownership, unavailable runtime, partial thread startup, API error mapping and real owned-container termination followed by recovery.

The required CI compares 50-sample offline corpora of the immutable R15 baseline and current revision on the same runner, with a 50% relative threshold plus the existing absolute noise floor. It also requires a full live/offline benchmark with 20+ offline samples and 3+ live repetitions, bound to the checked-out commit and scanned image ID. Safety ceilings are offline core/API p95 500 ms, live total p95 20,000 ms and live query p95 8,000 ms. These deliberately generous engineering thresholds are not performance promises or baseline measurements. The actual reports and results are retained as CI artifacts; the independent controlled-host live comparison remains open.

The offline stable-contract tests also cover an entire removed table with an old-client
column requirement. They assert exact finding order for both column input orders and
check that retaining the table produces no removal findings. The CLI must match the API
report and exit code for each case. The v1 schema identities remain frozen.

## Upgrade, rollback and support

See [compatibility and maintenance policy](support-policy.md). Keep the previous verified archive and its runtime recipe, preserve original JSON reports, compare hashes from a trusted source and prepare the new runtime explicitly. No live rehearsal is a production migration; no automatic database upgrade or rollback of production data is supported. A rollback means restoring the previous verified application archive/recipe and rerunning synthetic acceptance in a new sandbox.

## Stable publication

The [stable review ledger](evidence/r16-stable-gates.json) has ten explicit open gates. Run:

```sh
python3 scripts/check_stable_readiness.py --commit "$(git rev-parse HEAD)"
```

Exit 1 means blocked, 2 means malformed evidence; exit 0 means candidate-bound records are complete, not that signatures or independent reviewers have been authenticated. The CI validation-only mode validates record structure while gates are open. It does not bypass release policy. The stable-shaped v1.0.0 archive is built and tested in CI without a tag or publication.

Require an actual published/verified beta, independent security/provenance and human acceptance, controlled benchmark and accessibility review, exact stable main acceptance, actual signed archive and SBOM, and maintainer decision. The current release workflow remains beta/rc draft-only; stable publication must be separately authorized after these gates are closed. See [R15 final runbook](r15-final.md) and [external acceptance protocol](r13-acceptance.md).

See [R16 closure](r16-closure.md) for the first CI's clean-source rejection, corrective worktree and detached review ledger procedure.
