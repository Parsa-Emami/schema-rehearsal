# R13 — Independent acceptance protocol and quality review

## Scope and evidence

The [registry](evidence/r13-registry.json) separates hosted test evidence from independent human acceptance. R01–R05 are not formally accepted, R06–R12 have hosted checks, and R13 hosted archive checks passed; independent acceptance remains open. The [R12 measured summary](evidence/r12-hosted-summary.json) records actual values extracted from its hosted job, not invented or production measurements.

## Automated clean-consumer acceptance

From a clean Git checkout with Python 3.11+ and Git:

```sh
python scripts/acceptance.py
python scripts/acceptance.py --live
```

The harness calls the real release builder with an isolated temporary output directory and a test-only version v0.0.0. It never creates a tag or publishes a release. It validates the raw archive and SBOM digests, checks essential SBOM fields, rejects archive links/path traversal/duplicate entries and extracts into a fresh directory. It invokes the packaged scripts from a separate consumer working directory with Python environment overrides removed. No third-party packages are required. The offline path verifies legacy pass/finding, upgrade, v1 validation, output parity, no-overwrite protection, tamper detection, invalid input, recovery and benchmark smoke. The live path additionally runs additive, destructive and rollback cases, then a cumulative restricted adapter sequence. The live path requires the pinned image and trusted Linux Docker host.

CI runs the live archive path in Local tests and the offline archive path on Linux, Windows and macOS in separate jobs. [R13 hosted CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/47999696910) passed Linux, Windows and macOS offline archive checks and Linux live archive acceptance. Browser acceptance remains headless Chrome only; no full accessibility or cross-browser certification is claimed. The harness emits a commit-bound JSON record, archive hashes, environment and individual elapsed checks. It explicitly records independent_human_review=false. Archive and SBOM hash checks do not verify signed provenance or package-level SBOM completeness.

## Independent external acceptance protocol

Recruit at least three consenting users who did not author this implementation (ideally a database engineer, backend engineer and platform engineer). Do not collect real databases, credentials, identifying telemetry or employer data. Give participants a clean checkout of the same candidate commit, documentation and a trusted test environment. Do not coach during timed tasks; record intervention if needed.

| Task | Acceptance criterion |
| --- | --- |
| Install and run offline | Correct pass/finding/invalid exit codes without undocumented steps |
| Run live additive and destructive | Identify old-client incompatibility and removed column correctly |
| Run rollback | Identify restored baseline and distinguish failure from committed changes |
| Review migration plan | Reject changed checksum; explain restricted adapter scope |
| Triage evidence in CLI and workspace | Correctly interpret lock bounds and missing evidence; no production claims |
| Reproduce benchmark | Record environment, raw report and limitations; no exact timing match required |
| Keyboard and browser checks | Import, filter, clear and configure using keyboard; record browser/assistive technology |
| Report failure and recover | Capture redacted error and resume with valid synthetic input |

Record task completion, elapsed time, interpretation errors, interventions, OS/browser/Python, candidate commit and evidence hashes. Compare workspace triage with CLI using counterbalanced task order. Advance the workspace only if observed triage improves without worse interpretation accuracy. No participants, interview results, scores or approvals have been recorded yet.

Use the [blank participant template](r13-participant-template.md). Keep completed forms private unless participants explicitly agree to publish redacted findings. Aggregate findings without participant identities.

## Release blocker triage

The registry lists open gates for main merge and candidate CI, active branch rules, image vulnerability/provenance, independent user tests, signed release verification, native-tool scope, browser/platform acceptance and controlled-host benchmarks. Assign each finding an ID, severity, reproduction, affected commit, proposed remedy, owner and evidence of retest. Block release for unresolved critical/high security or correctness failures; record explicit scope exclusions for unsupported features. A successful automated job does not close an external gate.

R14 should consolidate installation and troubleshooting documents. R15/R16 must not assert independent acceptance or publish a stable release while mandatory gates remain open.
