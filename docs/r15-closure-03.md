# R15-CLOSURE-03 — Local runtime promotion

## Evidence and decision

The [R15-CLOSURE-02 candidate job](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48009402889/job/147283389869) reported zero scanner findings and passed all seven fixed scenarios on one experimental non-root image ID. The [recorded evidence](evidence/r15-nonroot-candidate.json) also preserves the failed original Alpine scan and its gosu attribution. Local tests including constraint passed. No independent security certification is implied.

The development candidate now uses the reviewed derivative as its only live runtime. This is a local-build distribution contract, not a published OCI image or a claim that every local build has the same digest. The base remains pinned and is used only for building; it is not directly run for live rehearsal. No scanner thresholds or findings are suppressed.

## Installation

On a trusted Linux Docker host, run from a verified checkout or archive:

```sh
python3 scripts/prepare_runtime.py
python3 rehearse.py additive
```

The preparation command pulls the fixed official base, builds the reviewed recipe without networking during build steps, labels the local image with base and normalized recipe hash, verifies its config and checks non-root identity and absence of gosu. Runtime inspection resolves the local tag to a full Docker image ID and verifies labels, OS and configured user. Execution uses that ID, not the mutable tag, with pull disabled, UID/GID 70, all capabilities dropped, bounded tmpfs, no network and existing CPU/memory/PID limits. Missing or mismatched runtime fails closed. Trusted CI pins its inspected ID via SR_RUNTIME_IMAGE_ID and uses it for all live tests.

Local metadata labels are not signed provenance; a trusted local Docker daemon, source archive and build host are prerequisites. A local preparation command does not independently scan the local build. Scan before using a rebuilt runtime; the previous candidate's zero findings apply only to its observed image ID. Inherited OCI layers can retain removed bytes; final-filesystem scans do not establish that historical layers are clean.

## Contracts and distribution

The v1 report image field accepts both prior postgres registry digests and full local sha256 image IDs. The latter identify the actual Docker config ID and are not registry manifest digests. Prior reports remain valid with the updated validators, but older v1 readers may reject the new form. This is a documented prerelease output compatibility extension. The browser's embedded schema is synchronized. The benchmark configuration records actual image ID, build base and recipe digest; a runtime change across trials fails the corpus.

The source SBOM identifies the optional build base and recipe hash, not a fictional published runtime digest. The archive verifier checks both source and recipe consistency. The built runtime's package inventory and scan are separate CI artifacts. Source package checks and full CycloneDX 1.6 validation remain mandatory.

## Mandatory CI

The required Local tests job builds the prepared image, scans it by local tag and binds scanner Metadata.ImageID to the recorded immutable ID, generates package-level SBOM and records scanner version, evidence digests and probe output. It rejects HIGH/CRITICAL findings and invalid coverage. It then runs the complete live contract, role, adapter, workload, benchmark and clean-archive acceptance suites against that exact ID. This replaces the separate experiment and direct-base scan because direct base execution is no longer supported; historical scan evidence remains recorded. No bypass of the required Local tests gate is introduced.

## Remaining publication gates

Promoted runtime CI and CodeQL, actual runtime SBOM review, independent image provenance and security review, active branch rules, independent human acceptance, main merge/main push CI, real signed draft artifacts, maintainer publication decision and live Pages acceptance are open. The previous experiment did not create a release, and this implementation does not create a tag or claim public beta publication.

The subsequent main acceptance passed; see [R15 main evidence](evidence/r15-main-acceptance.json). Signed release and independent acceptance remain open.
