# Maintenance operating handbook (R18)

## Abandoned runner assignments

GitHub can report an archive matrix as `abandoned` when a runner never
starts, as observed in [run 52514580236](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/52514580236/job/162477068353).
Preserve the outcome in the aggregate report. The collector returns exit
1 and verification refuses this evidence. Retry the affected runner and
check all dependent jobs on the same commit before preparing a draft.

## Current release status

No published release was returned by the public GitHub Releases API on 2026-12-08; no tag was returned by the matching-refs query. R15 draft-only beta automation is merged; stable publication is disabled. This is a point-in-time observation, not a substitute for checking [Releases](https://github.com/Parsa-Emami/schema-rehearsal/releases). R16 main CI passed at 24e1dcd57659df095e36c512d5930dbe27eb0884 ([CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48024584318)). R17 and R18 acceptance require their own evidence.

## Operational cadence

| Frequency | Operation | Evidence |
| --- | --- | --- |
| Weekly, Monday 04:23 UTC | Full existing CI, including prepared-runtime scan and package SBOM, live/compatibility, reliability, archive and performance gates | [CI workflow](https://github.com/Parsa-Emami/schema-rehearsal/actions/workflows/ci.yml) |
| Weekly, Monday 06:00 UTC | Dependabot GitHub Actions update proposals | [Open PRs](https://github.com/Parsa-Emami/schema-rehearsal/pulls) |
| Weekly, maintainer | Review failures, security findings, open dependencies and community feedback | Issue/PR evidence |
| Monthly, maintainer | Review PostgreSQL base digest, scanner/toolchain versions, upstream provenance/advisories, debt and supported scope | Reviewed PR and actual test results |
| Before every release | Re-run exact-main checks and review signed artifacts, independent acceptance and limitations | [Beta runbook](r15-final.md) and [stable gates](evidence/r16-stable-gates.json) |

The scheduled CI and main manual dispatch also run a read-only maintenance-report job after its three prerequisite jobs. It summarizes aggregate check results, source/current-main equality, public repository counters and draft/published release inventory. Raw issue/release content and identities are not retained. Reports are stored as CI artifacts for 30 days. The report is not a release authorization, an authenticated independent review or an availability guarantee. A scheduled run may be delayed or disabled by GitHub; verify actual run history and use manual dispatch on main if needed. No recurring execution has been verified before merge.

## Maintenance health dashboard

Open [Actions](https://github.com/Parsa-Emami/schema-rehearsal/actions/workflows/ci.yml), select a schedule or main dispatch run, inspect the three upstream jobs and the Scheduled maintenance evidence job, then download the maintenance-health artifact. The report's status is checks_passed only when every upstream result is successful and the checked-out SHA still equals the observed main SHA; failure, cancellation, skipping or stale revision is attention_required. Missing or inconsistent data fails the report rather than producing a green result. The reported release counts distinguish drafts, published prereleases and stable-named releases; a release name is not proof of signature verification. The dashboard uses existing GitHub run summaries and artifacts; no hosted dashboard or telemetry service is needed.

## Security incidents and dependency updates

For a new high/critical runtime finding, block release, preserve the exact image ID and scanner evidence, assess the affected component and prepare a reviewed PR. Do not weaken thresholds, suppress findings merely to pass or alter protected branch rules. Update only reviewed pins; record source, licenses, changes, scanner database freshness and full CI acceptance. Never automatically merge Dependabot PRs. The base image and tools installed by workflows need separate manual upstream review; Dependabot's Actions coverage is not a comprehensive advisory feed.

For a suspected vulnerability, follow [private security reporting](../SECURITY.md). Do not post credentials, exploitable private reports or personal data. Record minimal incident timeline, scope, affected versions and remediation evidence privately, then coordinate public disclosure after review. No automatic security advisory publication or guaranteed response deadline.

## Release lifecycle and support

Follow [support policy](support-policy.md). No stable line or LTS version exists until an actual stable release is published. Keep source, archive, signatures, original reports and build recipe revisions separately; use verified previous application artifacts for rollback, never a production database migration. A failed scan or missing artifact blocks promotion. Drafts require manual review and a deliberate publication decision. Do not create replacement tags by moving existing release tags.

## Operational handoff

The [technical debt registry](evidence/r18-technical-debt.json) and [roadmap review](r18-roadmap-review.md) remain open until evidence closes each item. A new maintainer needs repository access, documented branch protection, the synthetic local fallback, access to private security reporting, and explicit release authorization. Verify all controls after ownership changes. Do not store tokens or passwords in Git or reports. Retain important release and independent acceptance evidence separately from expiring CI artifacts. Re-run the [developer checks](development.md), inspect the runtime and release runbooks, then execute a scheduled or manual main CI. Only an observed successful run is operational acceptance.

## Recheck a downloaded report

Main pushes also exercise the read-only collector. Each run reads back its report against a second observation of main. For a weekly or manual acceptance check, download the artifact from the successful main run. Look up the current main SHA, run ID, attempt and event independently in Actions.

```sh
python3 maintenance_health.py --verify-report sr-maintenance.json \
  --main "$MAIN_SHA" --run-id "$RUN_ID" --attempt "$ATTEMPT" --event "$EVENT"
```

Select the actual event (`schedule`, `workflow_dispatch` or `push`). The offline check requires matching identities, all three successful jobs, reconciled issue and release totals, and a UTC observation within eight days (one weekly interval plus one day for scheduling delay). An old, future, incomplete, mismatched or unsuccessful report exits 2. Recheck the GitHub run and artifact origin separately. This consistency check cannot authenticate a supplied JSON file, grant release permission, or turn a push run into evidence of scheduled execution.
