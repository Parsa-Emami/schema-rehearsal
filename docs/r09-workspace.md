# R09 — Experimental local evidence workspace

Serve the static files from a clean checkout:

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open http://127.0.0.1:8000/workspace/ in a modern browser. The same files are suitable for the existing GitHub Pages documentation site after merging and deployment. The workspace does not execute Docker or SQL, expose a network API, upload reports, persist them in browser storage, or require a third-party JavaScript package.

Import a v1 run report using the file picker. A labelled illustrative demo uses fabricated values, not measured evidence. The report view displays supplied offline lock data or synthetic live snapshots, column/index/constraint differences, integrity comparisons, lock interval meters, client probes, findings and raw JSON. The configuration builder downloads a v1 request for CLI execution. Clear removes displayed data and invalidates pending file reads. Browser validation checks bundled v1 schemas and rejects duplicate keys, malformed UTF-8/JSON, oversized inputs and nesting beyond 64 levels. The browser uses safe integers; JSON numeric spelling may differ from strict Python integer validation. It validates report shape, not authenticity or semantic completeness.

Use a trusted local origin for sensitive reports; the Pages copy is intended for public synthetic examples only. A restrictive CSP, text-only DOM construction, bounded imports and no external resources reduce exposure. Browser extensions, compromised hosting and local screenshots remain outside the threat model.

## Verification

```sh
node --test tests/workspace.test.cjs
```

The required CI job also runs a local headless Chrome browser harness testing mobile layout, illustrative report, lock meters, filtering, clearing, malicious markup as text, invalid import and request creation. It is not a comprehensive cross-browser or assistive-technology certification.

## Pilot gate

R09 is an experimental prototype, not a validated product decision. Recruit at least three candidate users from R03/R13. Have them triage the same passing, destructive and rollback reports with CLI and workspace, record completion time, interpretation errors, task completion and feedback, and obtain consent before recording observations. Advance the workspace only if evidence shows improved triage without worse interpretation accuracy. No pilot results are claimed.
