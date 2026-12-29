# Changelog

## Unreleased

- Verify the complete source tar stream against the specified Git revision before running release consumer checks.
- Add a reproducible CycloneDX serial number bound to the source archive and inventory. Compare the signed SBOM predicate with the candidate before creating a tag.
- Bind R18 maintenance reports to the run, attempt, event and main revision. Reconcile retained reports against the weekly reporting window and aggregate counts.
- Cover removed-table column and old-client findings, deterministic ordering and the retained-table control without changing the v1 schemas (#14).

- Add an offline proof of concept, synthetic fixtures and tests.
- Add repository policies and a draft-release pipeline.

- Add experimental isolated PostgreSQL rehearsals with synthetic concurrency, snapshots, compatibility probes and rollback tests (R07 acceptance pending).
- Expand R07 with bounded fixtures, multi-table data evidence, index and constraint snapshots, lock bounds, concurrent-worker acceptance and a digest-pinned PostgreSQL image.
- Add contract v1 JSON Schemas, unified CLI, local Python API, explicit legacy upgrades and no-overwrite evidence export.
- Add an experimental static evidence workspace with local report import, contract validation, visualization and request configuration (R09 pilot pending).
- Add restricted Flyway-style SQL discovery, SHA-256 plan verification and cumulative isolated PostgreSQL migration rehearsals with fail-stop reports.
- Harden PostgreSQL roles, Docker privileges, JSON and direct execution boundaries; add evidence digest verification, security regressions and optional image SBOM inventory.
- Add R12 reproducible synthetic offline/live benchmark corpus, phase and workload timings, optional cgroup measurements, regression comparison and hosted measurement job.
- Add clean consumer archive acceptance, multi-platform offline CI, live packaged smoke/acceptance, R12 measured evidence summary and independent pilot protocol.
- Add R14 onboarding, Python API, troubleshooting, developer and release guides, architecture ADR, responsive documentation portal and executable documentation checks.
- Add canonical beta/rc versioning, deterministic source packaging, actual candidate verification, pinned image scanning and package inventory evidence, and draft-only signed prerelease automation (R15 acceptance pending).
- Record the actual R15 image-security blocker, rotate the candidate PostgreSQL digest, strengthen scan coverage, add pinned full project SBOM schema validation and require live main rules at release preflight.
- Record Alpine scan and live regression evidence; add non-root derivative build/scan/probe experiment, image-identity checks, blocking scan target attribution and redacted SQLSTATE diagnostics without waiving the release gate.
- Promote the reviewed non-root local runtime, bind full acceptance and scanner evidence to immutable image IDs, extend v1 report identity compatibility and align build-base/recipe SBOM and consumer verification.
- Record actual main acceptance, add exact-commit gated manual beta draft dispatch, strengthen signer verification and document the maintainer publication runbook. No release published.
- R16: freeze v1 contract identities and golden reports, harden cleanup and worker shutdown, add scanner malformed-input checks, real fault recovery and repeated synthetic reliability acceptance, same-runner offline regression comparison, full-corpus safety ceilings, stable-shaped archive acceptance and candidate-bound review ledger. Stable publication remains disabled pending independent acceptance and signed beta/stable evidence.
- R16 closure: isolate full benchmark in exact clean worktree after observed dirty-source rejection; freeze stable gate requirements and document detached exact-candidate review procedure. Final acceptance remains pending.
- R17: publish scoped starter issues, contributor onboarding and tutorial, feedback routing, read-only issue triage recommendations and observed adoption baseline. Community uptake and release publication remain unverified.
- R18: weekly full-CI maintenance schedule, read-only aggregate health report, explicit release inventory, dependency review cadence, debt registry and final roadmap/operational handoff. No automatic release or completed independent acceptance is claimed.
