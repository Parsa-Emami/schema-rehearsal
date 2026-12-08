# R16 closure — engineering acceptance and maintainer handoff

## Observed CI failure

The [first R16 CI run](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/48021953954) passed 85 live-suite tests, same-runner offline regression comparison with no findings, and the complete eight-case benchmark measurement. The performance gate rejected the report because its Git source was marked dirty. All measured p95 maxima were below configured ceilings; this is diagnostic evidence, not a passing performance gate. See [the observed record](evidence/r16-first-ci.json).

The corrected workflow checks that tracked source matches HEAD, logs Git status, creates an isolated detached worktree at the exact checked-out SHA, checks cleanliness before and after the benchmark, and writes output outside the source tree. The existing strict source gate and numerical ceilings remain unchanged. No dirty report is accepted. The 14-cycle suite and stable archive were skipped in the failed run; fresh CI must complete them.

## Independent review and immutable candidate

The stable gate requirements are fixed in the validator. For a future reviewed commit, copy the [blank ledger](evidence/r16-stable-gates.json) to a separate review directory **outside the checkout**. Record the exact candidate SHA and actual reviewer/evidence for each gate. Do not modify the candidate to embed its own SHA: that would change the revision being reviewed. Validate the detached ledger against the candidate:

```sh
python3 scripts/check_stable_readiness.py --record /path/to/review.json --commit "$(git rev-parse HEAD)"
```

A complete record is not cryptographic verification or authorization to publish. Store the reviewed ledger with the acceptance issue or release evidence, preserving revision identity and excluding personal or production data. Independent people must perform the applicable [external acceptance protocol](r13-acceptance.md) and provenance/security review. Do not mark those gates accepted on the basis of CI alone.

## Release order

1. Confirm all R16 PR checks and protected main integration; confirm a separate main push CI for the exact revision.
2. Complete the R15 beta acceptance and actual draft signing/publishing using the [beta runbook](r15-final.md). The existing main R15 revision can be used before R16 merge if it remains current and approved.
3. Independently review stable scope, platform/accessibility, runtime provenance, controlled live benchmark repetition, reliability, upgrade and support.
4. Prepare and verify actual stable signed artifacts via a separately approved stable release workflow; verify exact source, SBOM and archive. The current automation only creates beta/RC drafts.
5. Publish v1.0.0 only after final maintainer review and every applicable gate. The current engineering remediation creates no tag or release.

The recorded initial run, and any later passing automated CI, do not close human acceptance or publication.
