# SchemaRehearsal roadmap

Database and backend teams need evidence on data preservation, lock duration and old-client compatibility before a migration.

Comparison candidates include Squawk, pgroll, Flyway, Liquibase and Atlas. Planned product stack includes Java, Spring Boot, PostgreSQL, Testcontainers and OpenTelemetry.

The proof of concept uses Python's standard library and runs locally on synthetic evidence. Validate the engine before investing in a UI. The flagship order is RecoverInvariant, SchemaRehearsal, and AgentActionProof. Advance remaining projects as user discovery and maintenance capacity justify them.

## Research and development

| Phase | Deliverable | State | Acceptance evidence |
| --- | --- | --- | --- |
| R01 | Problem research | Draft | Document baseline workarounds, candidate users and the evidence they need. |
| R02 | Competitive analysis | Planned | Compare one reproducible workflow across the reference tools. Record versions and trade-offs. |
| R03 | User discovery | Planned | Interview three candidate users and validate the proposed workflow and evidence format. |
| R04 | Product specification | Draft | Define the MVP input, output, acceptance fixtures, compatibility and exit behavior. |
| R05 | Architecture | Draft | Review trust boundaries, isolation and failure behavior. Record decisions as ADRs. |
| R06 | Proof of concept | Implemented | Run the local CLI against passing, failing and invalid fixtures. |
| R07 | Core engine | Hosted and main tests passed; merged | Collect snapshots and measured lock durations from disposable PostgreSQL. Add synthetic concurrent workload and verify compatibility against old and new clients. Record errors and rollbacks alongside the evidence. |
| R08 | CLI / API | Hosted and main tests passed; merged | Version the fixture and output contracts. Add upgrade and invalid-input coverage. |
| R09 | Web workspace | Experimental prototype; hosted tests passed; pilot pending | Ship a local UI only if pilot feedback shows that it improves the evidence triage workflow. |
| R10 | Integrations | Restricted adapter hosted tests passed; native-tool acceptance pending | Add a local adapter around one reference tool with reproducible fixtures and no mandatory paid credentials. |
| R11 | Security hardening | Hosted tests passed; external assurance pending | Run input-boundary tests and security checks. Exercise pull-request protection and extend the model for live integrations. |
| R12 | Benchmark | Hosted measured corpus passed; controlled-host comparison pending | Run the included microbenchmark as a baseline. Add a representative corpus and report median, p95 and machine configuration. |
| R13 | Independent testing | Hosted archive checks passed on Linux, Windows and macOS; independent human review pending | Have external users repeat the demo and confirm failure evidence from a clean checkout. |
| R14 | Documentation | Hosted checks passed; Pages deployed and reachable | Publish setup, architecture, troubleshooting and versioned CLI documentation. Extend product documentation as R07 integrations land. |
| R15 | Public beta | Merged main hosted acceptance and runtime scan passed; signed beta publication and independent acceptance pending | Publish an explicitly marked pre-stable release after reviewing CI, SBOM, signing verification and known limitations. |
| R16 | Stable release | Corrected PR CI passed; engineering merged; independent gates and publication pending | Close acceptance gaps, verify reproducible release artifacts and publish compatibility and maintenance policies. |
| R17 | Community development | Starter issues and community infrastructure committed; CI and independent participation pending | Triage public feedback and publish independently reproducible contribution tasks. |
| R18 | Continuous maintenance | Scheduled maintenance and evidence reporting implemented; CI, merge and first main run pending | Review dependencies and CI on a recurring basis. Publish changelogs and document supported versions. |

## Open-source release checklist

| Priority | Requirement | Evidence and remaining work |
| --- | --- | --- |
| P0 | Working software | R06 CLI present; R07B seven synthetic scenarios passed hosted tests; R08 hosted tests passed; R09 pilot pending |
| P0 | OSI license | LICENSE |
| P0 | Free core and local operation | Standard-library runtime; RULES.md |
| P0 | Installation and English README | README.md |
| P0 | Unit tests | Direct engine assertions in tests/ |
| P0 | Integration tests | CLI with synthetic fixtures and restricted Flyway-style adapter; native tool execution pending |
| P0 | End-to-end tests | Hosted clean-archive and Chrome E2E checks passed; independent testing pending |
| P0 | CI/CD | [Initial hosted CI passed](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/45611452177); draft-release workflow committed |
| P0 | Branch protection | [Active Protect main ruleset](https://github.com/Parsa-Emami/schema-rehearsal/rules/28073887) and .github/rulesets/main.json |
| P0 | Required checks | Local tests and Dependency and secret checks required on main |
| P0 | Security policy and threat model | SECURITY.md and docs/threat-model.md; private vulnerability reporting enabled |
| P0 | Dependency scanning | Stdlib inventory and manifest/action pin guard; lockfile advisory scan required when dependencies land |
| P0 | Secret scanning | Pinned Gitleaks ran successfully in hosted CI; local command in RULES.md |
| P1 | Signed artifacts, SBOM and provenance | Draft release workflow and local artifacts; signing and delivery unverified |
| P1 | Reproducible benchmark | R12 synthetic corpus, regression comparator and hosted measurement job; controlled-host baseline pending |
| P1 | Architecture and ADRs | docs/architecture.md and docs/adr/ |
| P1 | Contribution, conduct and issue/PR templates | Repository templates committed |
| P1 | Documentation site | [Published documentation](https://parsa-emami.github.io/schema-rehearsal/) from main:/docs |
| P1 | Synthetic demo and API documentation | examples/ and docs/cli.md; network API planned only if needed |
| P1 | Changelog, semantic versioning and maintenance | CHANGELOG.md and CONTRIBUTING.md; release pending |

See [R15 final acceptance evidence](docs/evidence/r15-main-acceptance.json) and [release runbook](docs/r15-final.md). See [R16 readiness](docs/r16-stable-readiness.md) and [stable review ledger](docs/evidence/r16-stable-gates.json). R15 and R16 require a green hosted CI run, active rules, signed-artifact verification, documented installation and a product demo that satisfies R07. Record an evidence link and commit for each completed release gate.

The bootstrap CI run and repository settings above were verified on 2026-11-25.
The [baseline commit](https://github.com/Parsa-Emami/schema-rehearsal/commit/4b68a793447c36ad59f02329992732f7404959c9) contains the offline prototype.

See the [R18 final roadmap review](docs/r18-roadmap-review.md), [maintenance handbook](docs/maintenance.md) and [technical debt registry](docs/evidence/r18-technical-debt.json). Scheduled checks are not independent acceptance or release authorization.
