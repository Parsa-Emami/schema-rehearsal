# Developer guide

The current implementation is Python standard library plus static HTML/CSS/JavaScript. Java/Spring Boot and other stacks discussed in the roadmap are proposals, not runtime requirements.

## Setup and checks

From a clean checkout, use Python 3.11+, Git and Node.js for the browser contract tests. Live tests additionally require a trusted Linux Docker environment and the prepared runtime in [R07](r07-rehearsal.md).

```sh
python3 -m unittest discover -s tests -v
python3 scripts/check_dependencies.py
node --test tests/workspace.test.cjs
python3 scripts/acceptance.py
python3 scripts/check_docs.py
```

On POSIX, run the live suite after preparing the runtime:

```sh
SR_RUN_POSTGRES=1 python3 -m unittest discover -s tests -v
python3 scripts/acceptance.py --live
```

Use the [benchmark methodology](r12-benchmark.md) to measure changes rather than inventing performance figures. The CI configuration also includes headless Chrome acceptance.

## Code map

| File | Responsibility |
| --- | --- |
| engine.py | Deterministic offline findings |
| contracts.py | Bounded reads and v1 validation |
| schema_api.py | Local in-process report API |
| schema_rehearsal.py | Unified CLI and atomic export |
| rehearse.py | Disposable PostgreSQL experiment |
| migration_adapter.py | Restricted file discovery and cumulative experiment |
| evidence_integrity.py | Raw file SHA-256 checks |
| benchmark_suite.py | Measurement and comparison |
| docs/workspace/ | Static experimental evidence UI |
| scripts/acceptance.py | Clean consumer archive checks |

## Change workflow

1. Pick an issue linked to the roadmap and state the acceptance criterion.
2. Keep changes small, maintain synthetic fixtures and avoid new dependencies unless reviewed.
3. Add negative and positive regression tests. Update canonical JSON schemas and embedded browser schemas together if changing a contract.
4. Run applicable local tests; record commands and actual results. Mark unrun checks honestly.
5. Update docs and changelog. Open a PR against main and wait for required checks.

See [contribution policy](../CONTRIBUTING.md), [engineering rules](../RULES.md), [architecture](architecture.md) and [security review](r11-security-review.md).

R16 adds [stable contract and reliability acceptance](r16-stable-readiness.md), same-runner benchmark regression checks and explicit stable evidence review. Use the [support policy](support-policy.md) when changing public behavior.
