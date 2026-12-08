# Release preparation and verification

No stable release is claimed by R14. The existing release workflow is designed to create a draft release from a semantic version tag on a commit reachable from main. R15/R16 must close the applicable gates in the [acceptance registry](evidence/r13-registry.json), including external image assurance and signed artifact verification. Do not create a tag simply to test packaging.

## Local build (does not publish)

```sh
python3 scripts/release.py v0.0.0
python3 scripts/acceptance.py
```

The first command builds dist/schema-rehearsal-v0.0.0.tar.gz, dist/sbom.cdx.json and dist/SHA256SUMS. The second builds a separate test archive and verifies it in a temporary directory. v0.0.0 is a test-only example, not a published release version.

## Verify a candidate

For an actual release, obtain the archive, SHA256SUMS and SBOM from its official GitHub release page. Check the expected SHA-256 independently; on Linux, from the download directory:

```sh
sha256sum -c SHA256SUMS
```

Use GitHub CLI attestation verification for the actual archive, replacing VERSION with the downloaded version:

```sh
gh attestation verify schema-rehearsal-VERSION.tar.gz --repo Parsa-Emami/schema-rehearsal
gh attestation verify schema-rehearsal-VERSION.tar.gz --repo Parsa-Emami/schema-rehearsal --predicate-type https://cyclonedx.org/bom
```

The attestation steps require network access and an installed, appropriately authenticated GitHub CLI. Confirm the repository, source revision, workflow identity, predicate, subject digest and SBOM correspondence. A checksum from the same untrusted source is not authenticity. The SBOM includes the pinned external PostgreSQL image, not its complete package inventory. Obtain a separate image SBOM, current vulnerability scan and provenance evidence.

## Release gate checklist

Confirm required hosted checks on the actual candidate, active main rules, clean archive tests, documented scope, license, supported platforms, security review, external acceptance and signed provenance/SBOM. Record actual evidence links and commit. The workflow creates a draft, not proof of public publication; a maintainer reviews it before any release is announced. A prerelease may disclose explicitly accepted noncritical scope exclusions but must not claim stable acceptance while mandatory gates are open.

See [R13 acceptance protocol](r13-acceptance.md), [engineering rules](../RULES.md) and [roadmap](../ROADMAP.md).
