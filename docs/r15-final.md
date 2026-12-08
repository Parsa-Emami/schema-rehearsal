# R15 — Final release closure

The [main acceptance record](evidence/r15-main-acceptance.json) describes commit 8bb60e9a41709856a9ca678492774d75d6e01407, not later revisions. All five main CI jobs, CodeQL, Scorecard, 70 live suite tests, seven scenario probes, full CycloneDX project validation and the exact-runtime vulnerability scan passed. Both public Pages endpoints returned HTTP 200. PR #9 was merged with the active ruleset.

## Create the signed draft

After merging the release-automation change through the required PR checks, confirm that **the new current main commit** passes its main push CI. The previous evidence must not be reused as approval for the new revision.

In GitHub Actions, open [Draft beta release](https://github.com/Parsa-Emami/schema-rehearsal/actions/workflows/release.yml), select Run workflow on main, enter version v0.1.0-beta.1 and paste the exact 40-character current main commit. This requests a draft, not publication. Alternatively, after the same checks, push the beta tag using a maintainer's authenticated Git client.

The dispatch validates version and expected source, requires successful main push CI and active branch rules, runs package checks, signs the archive with build and SBOM attestations and verifies the signer workflow and source digest. It creates a lightweight tag on the verified commit only after verification and then creates a draft prerelease. The tag-triggered path remains supported. Existing tags are not overwritten. If a tag was created but draft creation failed, inspect the tag target and rerun the failed release job or use the existing tag path after checking main; do not move the tag. A draft failure must not be reported as publication.

## Review before publishing

Use the actual draft artifacts, not examples or historical hashes. Confirm the archive checksums, signed provenance and SBOM correspondence, source revision, exact runtime scan and SBOM, active protection and documented scope. Independent reviewers must assess runtime provenance and residual inherited-layer risks, and complete the applicable [external acceptance protocol](r13-acceptance.md). Record evidence rather than asserting approval. A maintainer must resolve the applicable open gates and explicitly publish the reviewed draft as a prerelease. Stable release is out of scope.

No actual release, tag, signed attestation or independent acceptance is claimed by this change. See [release verification](release.md) and [acceptance registry](evidence/r13-registry.json).
