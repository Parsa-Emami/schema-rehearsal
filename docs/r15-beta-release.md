# R15 — Beta release engineering

Target: v0.1.0-beta.1 (proposed first public prerelease). R14 [hosted CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48001593544) and CodeQL passed. This phase does not create a tag or claim that a beta has been published.

## Reproducible source artifacts

The builder accepts canonical stable, beta and release-candidate version strings for local builds. Git creates a tar from HEAD; gzip uses a fixed timestamp and no stored filename. The same commit, tag, Git/Python/compression toolchain and build environment must yield identical bytes. CI builds twice in separate temporary directories, compares all bytes and verifies the actual beta package. Cross-toolchain bit-for-bit equivalence is not claimed. Existing destinations containing release files are refused.

```sh
python3 scripts/release.py v0.1.0-beta.1 --output-dir beta-dist
python3 scripts/verify_release.py beta-dist --tag v0.1.0-beta.1 --commit "$(git rev-parse HEAD)"
```

The verifier checks SHA-256 records, project-specific CycloneDX 1.6 inventory, source-commit metadata, dependency reference, archive boundaries, exact pinned image in packaged code and black-box consumer behavior. It is not a general CycloneDX schema validator. R15-CLOSURE adds a separate pinned CycloneDX CLI schema check against version 1.6 in read-only CI and release preflight; acceptance is pending. Run with --live only after acquiring the pinned image on a trusted Linux host. Verification executes packaged code; do not run it on an unauthenticated third-party archive.

## External image review

The read-only PostgreSQL image security CI job scans the exact digest with Trivy, retains all severities including unfixed vulnerabilities, exports a package-level CycloneDX image SBOM and stores scanner version, checksums and raw evidence for seven days. Any reported HIGH or CRITICAL finding blocks the job; missing or malformed evidence fails closed. Scanner version and action commit are pinned; its database is refreshed, not immutable. Review the [upstream scanner release](https://github.com/aquasecurity/trivy-action/releases/tag/v0.36.0) and [upstream supply-chain advisory](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23) before updates. The scanner runs without release write permissions or secrets and without action caching. Check freshness, scanner provenance, package coverage and the actual image provenance separately. A successful scan does not prove absence of vulnerabilities.

## Draft-only release workflow

Tag-triggered automation accepts beta/rc tags only. Its read-only preflight requires a tag on current main, successful main push CI for that exact commit, and fresh package/documentation checks. A separate release job builds and verifies artifacts, creates build provenance and CycloneDX SBOM attestations using the pinned official action, verifies both attestations through GitHub CLI, and creates a draft prerelease. It does not publish the draft. Stable publication is deliberately not enabled in R15.

Before public release, independently check the candidate commit, actual main CI, active rules, image provenance/scan, full SBOM schema validation, signed attestations and supported scope. Review the [open gates](evidence/r13-registry.json) and [release notes](beta-release-notes.md). No open high/critical security or correctness finding may be waived by merely editing a status. A draft is not a release.

## Current status

Candidate packaging, verification and CI automation implemented. R15 packaging and product tests passed, but the previous image security gate failed. See [R15-CLOSURE](r15-closure.md). Replacement-image CI and scan, independent provenance, schema validation results, main merge, signed draft, review and public publication remain pending. R09 pilot and R13 independent human acceptance remain open. No release tag created.

R15-CLOSURE-03 supersedes direct upstream execution with a [reviewed local runtime](r15-closure-03.md). The required Local tests job now scans the exact prepared image ID before full live acceptance. Earlier direct-image scan failures remain historical evidence. The source SBOM records the build base and recipe, while the runtime package SBOM is generated separately. No release has been created.
