# R15-CLOSURE — Beta release remediation

## Observed blocker

[R15 CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48003549307) passed local, reproducible packaging, documentation, live database, benchmark, cross-platform archive and dependency/secret checks; CodeQL passed. The [image security job](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48003549307/job/147264190034) rejected the previous digest: 2 CRITICAL, 98 HIGH, 166 MEDIUM, 176 LOW and 16 UNKNOWN finding tuples. See [measured evidence](evidence/r15-image-blocker.json). The failure is not waived. Scanner findings do not by themselves establish exploitability.

## Remediation candidate

The runtime, CI pulls and scan inputs, and installation guide now consistently reference the official PostgreSQL 16.16 Alpine image index:

```text
postgres@sha256:5f667e716d3899b935aa34bea216fafc64aab6aa26636dae2db76881b526e614
```

Source: [Docker Hub official image layer details](https://hub.docker.com/layers/library/postgres/16-alpine/), observed 2026-12-08. This is a candidate, not a verified vulnerability fix. Live tests and benchmarks must run again against it. CI's scan covers its Linux runner platform; other architectures require separate evidence. The earlier benchmarks and image security findings concern the previous digest and must not be presented as measurements of the replacement.

The scanner now explicitly lists OS packages and rejects empty OS inventories. Its evidence hash covers exactly the bytes parsed. The HIGH/CRITICAL threshold is unchanged. No ignore list, severity suppression or continue-on-error has been introduced.

## Additional release gates

- Read-only CI and release preflight use CycloneDX CLI 0.33.0 with the [pinned Linux amd64 manifest](https://hub.docker.com/layers/cyclonedx/cyclonedx-cli/0.33.0/images/sha256-c9a9886988553e376c8d94e1db337e700c80e297b79fd4d21b915f693a8c8e9d) to validate the project SBOM against schema 1.6. Only the generated SBOM is mounted read-only, networking is disabled and capabilities are dropped.
- Release preflight queries the live main branch rules and checks deletion, non-fast-forward, PR and required check rules. It does not alter the rules or substitute for independent review.
- Main push CI, package reproduction, signed attestations and maintainer review remain prerequisites. No release tag or public beta is created by this remediation.

## Open gates

New digest live and security acceptance, full project SBOM validation results, independent image provenance and scanner evidence review, active branch-rule verification results, main merge and CI, signed release artifacts, external acceptance and actual Pages deployment/public beta remain open. If the replacement still reports HIGH/CRITICAL findings, retain the blocker and investigate patched upstream images. Do not weaken the gate or publish a misleading release.

Follow-up: [R15-CLOSURE-02](r15-closure-02.md) records the failed Alpine scan and constraint test, successful full schema validation, and the separate non-root derivative experiment.
