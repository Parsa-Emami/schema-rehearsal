# Compatibility, upgrade and maintenance policy

**Proposed stable policy; no v1.0.0 release or service-level agreement exists yet.**

## Compatibility

The documented local CLI, Python API and versioned JSON v1 request/report are the intended stable public boundary. Patch releases must not introduce incompatible changes to that boundary. A minor release may add opt-in capabilities while preserving documented v1 behavior. Breaking changes require explicit major/contract versioning, a migration guide, deprecation notice and golden regression tests. Contract version is distinct from product version. Internal helpers, experimental workspace features, adapter and benchmark evidence have their own scope/version and are not implied stable by v1 contract.

Supported scope and verification limits are in [R16 readiness](r16-stable-readiness.md). Do not infer support for arbitrary platforms, real databases, migration tools or inaccessible filesystem semantics. No cloud service or paid account is required for core use.

## Upgrade and rollback

1. Verify the release archive SHA-256, provenance and signed SBOM using the [release guide](release.md). Do not execute unverified downloaded code.
2. Preserve previous source/archive, recipe hash, version, reports and trusted hashes in separate directories. Use new paths for all output; never overwrite original evidence.
3. Extract verified source into a new directory, run the offline quickstart and contract tests, then explicitly prepare its local runtime if live testing is required.
4. Run synthetic acceptance before switching automation. Verify the local image identity and current scan evidence; labels are not signatures.
5. To roll back, restore the previous verified checkout/archive and its own runtime recipe; run its preparation/acceptance again. Do not reuse a mutable tag as proof of identity. Preserve newer reports separately if an older reader cannot validate their image ID form.
6. If cleanup cannot be confirmed, inspect only your experiment's exact container name on your trusted host; do not remove unrelated containers. See [troubleshooting](troubleshooting.md).

The product does not persist a user database or migrate production data. Rollback of a failed synthetic transaction is tested inside a disposable sandbox; production rollback is outside scope.

## Maintenance and security

The maintainer should review dependency and scanner advisories, pinned Docker base and actions, CI failures, issue queue and compatibility changes at least monthly and before a release. High/Critical runtime findings block release until remediated and verified; do not suppress findings merely to pass CI. Review upstream licensing/provenance and package inventories before updating the base or scanner. Record actual checks and scope exclusions in the changelog and evidence registry. Re-run full runtime scan, live tests, benchmark and archive acceptance for each changed build. Report vulnerabilities privately via [SECURITY.md](../SECURITY.md). Support is best effort; no response-time SLA or fixed security patch timeline is promised.

Maintain at most the latest stable major line when an actual stable release exists; publish exact supported versions and end-of-support decisions with release notes. Before v1.0.0, only the current reviewed development revision is maintained on a best-effort basis. R18 defines a weekly full-CI cadence, evidence reporting and manual dependency review in the [maintenance handbook](maintenance.md). The schedule is not a claim that a successful maintenance run has already occurred.
