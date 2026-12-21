# R18 — Final roadmap review and evidence boundaries

This is a maintainer engineering review, not independent certification. The original 18-phase roadmap is the scope reference; maintenance continues after implementation.

| Phase | Observed engineering state | Outstanding acceptance |
| --- | --- | --- |
| R01 | Problem research draft | Baseline workarounds and user needs |
| R02 | Comparison candidates identified | Reproducible tool comparisons |
| R03 | Discovery planned | Three independent candidate users |
| R04 | Draft specification and versioned contracts | Independent product scope acceptance |
| R05 | ADRs and implemented local architecture | Independent trust-boundary review |
| R06 | Offline prototype implemented | Covered by later hosted checks |
| R07 | Synthetic PostgreSQL runner merged | No production migration claim |
| R08 | Versioned CLI and Python API merged | Supported scope, external acceptance |
| R09 | Experimental static workspace deployed | Pilot and accessibility review |
| R10 | Restricted Flyway-style adapter merged | Native-tool behavior comparison |
| R11 | Security controls and exact-runtime scan passed | Independent provenance and security review |
| R12 | Synthetic benchmarks and regression gates passed | Controlled-host live comparison |
| R13 | Hosted archive acceptance on three platforms | Independent human acceptance |
| R14 | Documentation tests and Pages deployment passed | External onboarding feedback |
| R15 | Signed-draft automation merged | Actual beta signing, verification and publication |
| R16 | PR and main CI passed, engineering merged | All ten stable review gates; actual stable release |
| R17 | Community tools merged in [R17](https://github.com/Parsa-Emami/schema-rehearsal/pull/16) | Real independent participation |
| R18 | Weekly, push and manual maintenance reporting with offline artifact verification | Final CI/merge and first real main scheduled or manual run |

The [R15 main acceptance record](evidence/r15-main-acceptance.json) and [R16 PR acceptance record](evidence/r16-pr-acceptance.json) describe exact observed revisions. [R16 main CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48024584318) completed successfully. The [R17 baseline](evidence/r17-adoption-baseline.json) is public aggregate attention, not independent adoption. The [R13 registry](evidence/r13-registry.json) and [stable review ledger](evidence/r16-stable-gates.json) retain open acceptance conditions.

## Architecture boundary review

- Offline parsing and CLI/API: standard-library only, bounded JSON, explicit exit semantics, golden v1 contracts and atomic no-overwrite output. External file provenance is not authenticated by parsing.
- Live runtime: pinned build base and reviewed recipe, local non-root image with immutable ID and resource/network restrictions. A trusted Linux Docker daemon is required; container isolation is not a full security boundary. Historical OCI layers and other platforms need separate review.
- Migration adapter: finite built-in SQL scenarios only, reviewed plans, no arbitrary SQL or live production connections. No native Flyway/Liquibase/Atlas integration claim.
- Evidence workspace: static local browser parsing without telemetry, not an HTTP execution API; current pilot remains open.
- Distribution: source archive, project SBOM, reproducibility and tested draft automation. No release publication or actual signed-artifact verification has been demonstrated.
- Governance: protected main, pinned Actions, dependency guard, private security reporting, read-only triage and maintenance reporting. No new mandatory service, account, package or automatic repository mutation.

See [architecture](architecture.md), [threat model](threat-model.md), [support policy](support-policy.md) and [maintenance handbook](maintenance.md). Final closure requires actual evidence for each open item in the [debt registry](evidence/r18-technical-debt.json). Do not declare 18/18 independently verified or production-ready.
