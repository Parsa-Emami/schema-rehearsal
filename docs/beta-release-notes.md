# SchemaRehearsal candidate

**Pre-release candidate — not stable or production-ready.** This document is preparation material, not a published release or evidence of signed artifacts.

## What's included

- Standard-library offline evaluator and versioned local CLI/Python API.
- Seven fixed synthetic PostgreSQL scenarios with snapshots, client probes and observed lock bounds.
- Experimental static evidence workspace and restricted Flyway-style import.
- Source archive comparison against the selected Git revision before consumer checks.
- SHA-256 evidence checks, synthetic benchmark corpus and regression comparator.
- Clean archive acceptance on Linux, Windows and macOS (offline); Linux live acceptance.
- English onboarding, reference documentation and troubleshooting.

## Known limitations

No arbitrary SQL, production connection, full Flyway/Liquibase/Atlas runtime, network API or security certification. Live rehearsal uses synthetic data, a trusted Docker daemon and a pinned external PostgreSQL image. The lock hold is artificially injected. Public demo inputs must be synthetic. Workspace pilot and independent accessibility review are pending. External image assurance and human acceptance are not inferred from hosted tests.

## Install and verify

See [installation](getting-started.md), [release verification](release.md) and [security review](r11-security-review.md). Download only a reviewed candidate from the official repository after publication. Check its SHA-256 and signed attestations before extraction or execution. The source archive includes docs and fixtures; no pip packages are required.

## Feedback

Use the [contribution guide](../CONTRIBUTING.md) and [private security reporting](../SECURITY.md). Report the exact revision, OS, Python and sanitized synthetic reproduction. Never attach production evidence or credentials.

The [acceptance registry](evidence/r13-registry.json) tracks open gates. Publication requires a separate maintainer decision with actual evidence.
