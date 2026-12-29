# Release preparation and verification

No stable or public beta release is claimed by R15. The release workflow accepts beta/rc tags and a gated manual dispatch on main. Both require current main and successful main push CI, verify signed attestations and create only a draft prerelease. See the [final release runbook](r15-final.md). See [R15 beta engineering](r15-beta-release.md). R15/R16 must close the applicable gates in the [acceptance registry](evidence/r13-registry.json), including external image assurance and signed artifact verification. Do not create a tag simply to test packaging.

## Local build (does not publish)

```sh
python3 scripts/release.py v0.0.0
python3 scripts/acceptance.py
```

The first command builds dist/schema-rehearsal-v0.0.0.tar.gz, dist/sbom.cdx.json and dist/SHA256SUMS. The second builds a separate test archive and verifies it in a temporary directory. v0.0.0 is a test-only example, not a published release version.

The CycloneDX serial number is a UUIDv5 URN computed from the archive SHA-256 and canonical inventory without the serial field. It stays stable across identical builds. The archive checker rejects stale or missing serials even when the checksums were regenerated. The serial is an identifier only. The release job also verifies the signature and compares the entire signed predicate with the shipped inventory before creating a tag.

## Verify a candidate

For an actual release, obtain the archive, SHA256SUMS and SBOM from its official GitHub release page. Check the expected SHA-256 independently; on Linux, from the download directory:

```sh
sha256sum -c SHA256SUMS
```

Use GitHub CLI attestation verification for the actual archive, replacing VERSION with the downloaded version and COMMIT with its verified source commit:

```sh
gh attestation verify schema-rehearsal-VERSION.tar.gz --repo Parsa-Emami/schema-rehearsal --signer-workflow Parsa-Emami/schema-rehearsal/.github/workflows/release.yml --source-digest COMMIT --deny-self-hosted-runners
gh attestation verify schema-rehearsal-VERSION.tar.gz --repo Parsa-Emami/schema-rehearsal --signer-workflow Parsa-Emami/schema-rehearsal/.github/workflows/release.yml --source-digest COMMIT --deny-self-hosted-runners --predicate-type https://cyclonedx.org/bom --format json > verified-bom.json
jq -e --slurpfile expected sbom.cdx.json '($expected | length) == 1 and any(.[]; .verificationResult.statement.predicate == $expected[0])' verified-bom.json
```

The attestation steps require network access and an installed, appropriately authenticated GitHub CLI. Confirm the repository, source revision, workflow identity, predicate, subject digest and SBOM correspondence. A checksum from the same untrusted source is not authenticity. The SBOM includes the pinned external PostgreSQL image, not its complete package inventory. Obtain a separate image SBOM, current vulnerability scan and provenance evidence.

After checking attestations, run the following in a trusted Git checkout containing the independently verified commit. Use a private, read-only copy of the download directory.

```sh
python3 scripts/verify_release.py /path/to/downloads --tag VERSION --commit COMMIT
```

Before extracting or running packaged code, the verifier compares the decompressed tar stream with Git's archive of that exact revision, including the version prefix, metadata and end of file. A missing commit or a different archive encoding fails closed. Use the release builder's Git version and archive settings when reproducing a mismatch. A successful source comparison does not authenticate a signer or approve publication.

## Release gate checklist

Confirm required hosted checks on the actual candidate, active main rules, clean archive tests, documented scope, license, supported platforms, security review, external acceptance and signed provenance/SBOM. Record actual evidence links and commit. The workflow creates a draft prerelease, not proof of public publication; a maintainer reviews it before any release is announced. A prerelease may disclose explicitly accepted noncritical scope exclusions but must not claim stable acceptance while mandatory gates are open.

See [R13 acceptance protocol](r13-acceptance.md), [engineering rules](../RULES.md) and [roadmap](../ROADMAP.md).

Stable release is not enabled by this beta workflow. See [R16 readiness and review ledger](r16-stable-readiness.md) for candidate-bound acceptance requirements and stable-shaped local packaging tests.
