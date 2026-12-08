# Community and contribution governance

SchemaRehearsal is a local synthetic migration-evidence project. The current repository is a development candidate, not a certified production migration tool. Participation is welcome before release; it does not imply external acceptance.

## Start here

Read the [quickstart](getting-started.md), [engineering rules](../RULES.md), [contributor guide](../CONTRIBUTING.md) and [task catalog](contribution-tasks.md). Use English for public technical reports. Pick one bounded task, comment to coordinate scope, reproduce on an exact commit, then open a focused PR with actual verification outcomes. No paid service, Docker or personal information is required for offline starter tasks.

## Feedback routing

| Topic | Channel |
| --- | --- |
| Reproducible defect | [Bug report](https://github.com/Parsa-Emami/schema-rehearsal/issues/new?template=bug.md) |
| Proposed feature | [Feature proposal](https://github.com/Parsa-Emami/schema-rehearsal/issues/new?template=feature.md) |
| Onboarding or workflow friction | [Feedback template](https://github.com/Parsa-Emami/schema-rehearsal/issues/new?template=feedback.md) |
| Vulnerability or suspected sensitive disclosure | [Private security reporting](../SECURITY.md), never a public issue |
| Project direction | [Roadmap](../ROADMAP.md) and scoped public issue |

GitHub Discussions is currently disabled. Issues are the supported public feedback channel; a maintainer may enable Discussions later if volume justifies moderation. No new forum or telemetry service is required.

## Triage and moderation

The maintainer reviews issues for synthetic reproduction, supported scope, expected versus actual behavior, duplicate reports, compatibility and security impact. The read-only Community triage workflow recommends a route from the issue event; it never posts comments, applies labels, assigns users, closes issues or prints raw issue text. Keyword routing is deliberately conservative and can produce false positives/negatives; it is not a secret scanner or security decision. Review suspected security disclosures privately without quoting sensitive data. No automatic stale closure.

Suggested cadence is weekly when capacity permits, with security/correctness blockers prioritized. No response-time SLA. Apply existing labels manually: bug, documentation, enhancement, accessibility, question, good first issue, help wanted, duplicate, invalid or wontfix. Explain closure decisions; never mark independent acceptance complete because CI passed.

## Governance and review

The maintainer owns release and architecture decisions; changes land through protected PRs with required checks. Contributors can propose ADRs, challenge scope and request reconsideration with reproducible evidence. Conflicts, harassment or private information are handled under the [code of conduct](../CODE_OF_CONDUCT.md). Never request credentials, production data, or paid accounts. Keep feedback minimal and anonymized when used in acceptance records. Do not advertise stars, downloads, external users, or reviews that have not been measured.

## Adoption

Track aggregate public repository counters and issue/PR activity separately from independent adoption. See [measurement protocol](adoption-metrics.md) and [independent acceptance](r13-acceptance.md). Maintainer-authored starter issues are infrastructure, not evidence of community uptake. Stable publication remains gated by independent review and signed artifacts.
