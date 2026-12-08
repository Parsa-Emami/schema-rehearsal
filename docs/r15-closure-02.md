# R15-CLOSURE-02 — Targeted runtime remediation experiment

[R15-CLOSURE CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48006330360) confirmed project CycloneDX 1.6 validation and offline/package acceptance. Alpine reduced scanner finding tuples from 458 to 61, but 1 Critical and 25 High remain, all reporting Go stdlib v1.24.6. One live constraint scenario returned execution_error (66 tests, one failure); the root cause is not established. See [recorded evidence](evidence/r15-alpine-blocker.json). The release remains blocked.

## Experimental derivative (not the runtime)

The [upstream Alpine template](https://github.com/docker-library/postgres/blob/master/Dockerfile-alpine.template) installs gosu and links su-exec for PostgreSQL 16; [gosu release history](https://github.com/tianon/gosu/releases) records builds with Go 1.24.6. This supports a hypothesis, not verified per-file attribution. The [reviewed recipe](../containers/postgres-candidate/Dockerfile) starts from the exact existing pinned base, removes gosu and its compatibility link from the final filesystem, and sets the existing postgres UID/GID 70. It adds no packages or downloads in the build steps. Old binary bytes can remain in inherited OCI layers; the experiment concerns absence from the merged runtime filesystem, not a claim that all historical layers are vulnerability-free.

The CI candidate job builds locally with networking disabled during build steps, checks non-root identity and absence of the helper, scans the exact local derivative and generates its SBOM. The evaluator checks Trivy's local image ID against Docker's observed ID and retains raw evidence. It uses the same strict High/Critical gate. The seven synthetic scenarios run using that immutable local ID, no external networking, all Linux capabilities dropped, no new privileges, and bounded temporary storage. Candidate evidence is an experimental envelope, not a v1 product report or published image. The normal CLI, release SBOM and pinned runtime still refer to the existing Alpine base. No base scan failure is waived.

## Live failure diagnostics

The legacy live CLI retains its JSON error shape and exit 2; fixed internal failure messages and a bounded SQLSTATE (when present) are emitted on stderr. This improves investigation without printing raw SQL, database error output or paths. No retry or suppression hides a failed constraint scenario. Regression tests check diagnostic extraction and candidate scan identity.

## Promotion and remaining gates

Require the candidate's actual scanner and scenario results, investigate any remaining vulnerabilities, review final filesystem/layer provenance and image inventory, and independently review the derivative build. A successful experiment alone cannot unblock release: the runtime would need an immutable published image digest (or a separately reviewed local-build distribution contract), matching report contracts and SBOM, and new full acceptance and security evidence for that exact runtime. Active branch rules, main CI, signed draft artifacts, user acceptance and live Pages/public beta remain open. No tag or release created.

Follow-up: [R15-CLOSURE-03](r15-closure-03.md) records the successful experiment and the new local-build runtime contract; promoted-runtime acceptance is pending.
