# SchemaRehearsal

**Rehearse schema changes. Inspect the evidence. Understand the failure before shipping.**

SchemaRehearsal evaluates migration evidence locally and runs fixed synthetic PostgreSQL experiments in disposable containers. It helps database and backend engineers explore schema changes, data preservation, old-client compatibility and lock observations.

**Development status:** experimental, not a stable release. R07–R15 engineering changes merged; main hosted acceptance and runtime scan passed on the recorded revision; independent human acceptance, external provenance review and signed beta publication remain open. R16 engineering merged after passing all PR checks; main acceptance and independent publication gates are separate. R17 community infrastructure and R18 maintenance engineering are in development; no stable release is claimed. See the [roadmap](ROADMAP.md) and [evidence registry](docs/evidence/r13-registry.json). See the [R15 final acceptance record](docs/evidence/r15-main-acceptance.json) for the exact tested revision.

## Quickstart

Requires Python 3.11+ and Git; no pip packages or account required. From a checkout containing this revision:

```sh
python3 schema_rehearsal.py run examples/request-v1.json
python3 check.py examples/finding.json
```

The first command exits 0; the second intentionally exits 1 and reports a removed column, a missing old-client column and a lock budget violation. Exit 2 means invalid input or execution/export failure. Offline lock timings are supplied, not measured.

For real measurements on synthetic data, prepare the reviewed local runtime using the [live rehearsal guide](docs/r07-rehearsal.md), then run:

```sh
python3 scripts/prepare_runtime.py
python3 rehearse.py additive
python3 rehearse.py destructive
python3 rehearse.py rollback
```

Expected exit codes: 0, 1 and 1 respectively. The experiment deliberately holds a lock; it is not a production timing estimate.

## Capabilities and scope

| Capability | Scope |
| --- | --- |
| Offline analysis | Deterministic schema, compatibility and supplied lock findings |
| PostgreSQL rehearsal | Seven fixed synthetic scenarios, snapshots, client probes and lock bounds |
| Versioned interface | CLI and local Python API; JSON request/report v1 |
| Workspace | Experimental static browser-based report explorer; no database access |
| Migration import | Restricted Flyway-style files; reviewed SHA-256 plans; cumulative execution |
| Evidence integrity | Raw byte digest comparison against a trusted hash |
| Benchmarks | Synthetic corpus, observed timings, optional resource counters, regression comparison |

No arbitrary SQL, production connections, full Flyway/Liquibase/Atlas runtime, HTTP API or security certification. The Docker host and local files must be trusted.

## Documentation

| Start here | Reference |
| --- | --- |
| [Installation and first report](docs/getting-started.md) | [CLI](docs/cli.md) · [Python API](docs/python-api.md) |
| [Live PostgreSQL](docs/r07-rehearsal.md) | [Migration integration](docs/r10-integrations.md) |
| [Experimental workspace](docs/r09-workspace.md) | [Benchmark methodology](docs/r12-benchmark.md) |
| [Troubleshooting](docs/troubleshooting.md) | [Architecture](docs/architecture.md) · [Threat model](docs/threat-model.md) |
| [Developer guide](docs/development.md) | [Release verification](docs/release.md) · [Beta release engineering](docs/r15-beta-release.md) · [Release blocker remediation](docs/r15-closure.md) · [Targeted runtime experiment](docs/r15-closure-02.md) · [Runtime promotion](docs/r15-closure-03.md) · [Final beta release runbook](docs/r15-final.md) · [Stable readiness](docs/r16-stable-readiness.md) · [Support policy](docs/support-policy.md) · [Independent acceptance](docs/r13-acceptance.md) |

[Documentation portal](https://parsa-emami.github.io/schema-rehearsal/) · [Measured hosted benchmark summary](docs/evidence/r12-hosted-summary.json)

## Contribute

Start with the [community guide](docs/community.md), [starter issues](docs/contribution-tasks.md), or [first-evidence tutorial](docs/tutorial-first-evidence.md). See the [adoption measurement protocol](docs/adoption-metrics.md) and [maintenance handbook](docs/maintenance.md).

Run `python3 -m unittest discover -s tests -v` and follow the [developer guide](docs/development.md). See [contributing](CONTRIBUTING.md), [engineering rules](RULES.md) and [security reporting](SECURITY.md). Use synthetic data and disclose unsupported or untested paths.

Licensed under [Apache-2.0](LICENSE).
