# SchemaRehearsal

Assess schema change evidence from isolated PostgreSQL rehearsals.

**Status** Offline proof of concept plus experimental synthetic PostgreSQL rehearsal (R07 hosted acceptance passed; R08 hosted tests passed; R09 hosted tests passed; R10 restricted migration adapter hosted tests passed; R11 hosted tests passed; R12 measured hosted benchmark passed; R13 archive acceptance pending). See the [roadmap](ROADMAP.md) for product acceptance criteria and release status.

## Overview

Database and backend teams need evidence on data preservation, lock duration and old-client compatibility before a migration.

## Quickstart

Requires Python 3.11 or later. Use a system Python installation. The core uses only its standard library and reads local files.


```sh
git clone https://github.com/Parsa-Emami/schema-rehearsal.git
cd schema-rehearsal
python3 schema_rehearsal.py run examples/request-v1.json
python3 check.py examples/pass.json
python3 check.py examples/finding.json
python3 -m unittest discover -s tests -v
```

The legacy finding command deliberately exits with status 1 and reports `lock_budget_exceeded`.

- [Independent acceptance protocol](docs/r13-acceptance.md)
- [Benchmark and performance methodology](docs/r12-benchmark.md)
- [Security hardening review](docs/r11-security-review.md)
- [Migration integration](docs/r10-integrations.md)
- [Experimental workspace](docs/r09-workspace.md)
- [Live PostgreSQL rehearsal](docs/r07-rehearsal.md)
- [CLI contract and examples](docs/cli.md)
- [Architecture](docs/architecture.md) and [threat model](docs/threat-model.md)
- [Project rules](RULES.md), [roadmap](ROADMAP.md), and [contributing](CONTRIBUTING.md)
- [Security reporting](SECURITY.md) and [license](LICENSE)
- [Published documentation](https://parsa-emami.github.io/schema-rehearsal/)
