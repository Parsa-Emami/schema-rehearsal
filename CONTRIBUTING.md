# Contributing

Start with the [developer guide](docs/development.md) and [roadmap](ROADMAP.md). Pick a reproducible issue tied to an acceptance criterion and describe the proposed change in English.

## Before opening a pull request

- Use synthetic inputs; do not include production data, credentials or identifiable telemetry.
- Keep changes scoped and explain any contract, security or dependency impact.
- Add positive and negative regression tests; update the canonical and browser schemas together when needed.
- Run the applicable commands in the developer guide, including documentation checks. Include actual results and mark unrun checks.
- Update the changelog and relevant documentation. Include expected behavior, reproduction and limitations in the PR.

Maintainership prioritizes correctness, compatibility, security and reproducibility over feature count. Required CI must pass before merge. Independent human acceptance is a separate gate. See [engineering rules](RULES.md). Report suspected vulnerabilities privately via [SECURITY.md](SECURITY.md).
