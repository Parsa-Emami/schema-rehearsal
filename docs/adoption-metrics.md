# Adoption measurement

The public baseline is recorded in [R17 baseline](evidence/r17-adoption-baseline.json), measured from GitHub before starter issues were created. Counts are point-in-time observations, not a guarantee of current totals. GitHub's open_issues_count includes pull requests. Stars and forks are attention signals, not installs, revenue, users or acceptance.

For a subsequent maintainer snapshot, obtain public repository metadata and paginate issue listings; distinguish issues and PRs, and count unique external contributors only when author and bot/maintainer classification can be verified. Report time, source URLs, coverage and limitations. Do not store usernames or user content in a public metrics file. Do not infer installs from traffic or star counts. Unknown metrics remain null.

Track: stars, forks, open non-PR issues, open PRs, external issue/PR counts where verified, merged external PRs, independent onboarding sessions, verified releases, and time to first maintainer response when enough timestamped observations exist. Record no adoption claim until the relevant evidence exists. Do not use bots, purchased stars, automated unsolicited outreach, scraping personal data or fabricated feedback.

The read-only triage workflow and catalog are contributor infrastructure. Measure their effectiveness only after real participants use them. A future R18 maintenance cycle can repeat the snapshot; no recurring collection is claimed here.

## Local aggregation

Save public repository metadata and a single JSON array combining all pages of open issues (including PRs) to a temporary directory, not Git. With GitHub CLI installed, for example:

```sh
gh api repos/Parsa-Emami/schema-rehearsal > /tmp/sr-repo.json
gh api --paginate --slurp 'repos/Parsa-Emami/schema-rehearsal/issues?state=open&per_page=100' | jq 'add' > /tmp/sr-issues.json
python3 community_metrics.py /tmp/sr-repo.json /tmp/sr-issues.json
```

The optional collection example uses GitHub CLI and jq; the aggregator itself needs only Python and makes no network request. It checks repository identity, uniqueness of open issues and reconciliation against GitHub's inclusive count. If counts change during collection, collect a fresh snapshot. Delete raw inputs when no longer needed. The output stores only aggregate counters and unknown adoption fields; it does not authenticate supplied snapshots.
