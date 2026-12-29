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

## Keyboard reproduction

Observed on Linux in headless Chromium 158.0.8127.0 at 360 × 800 and
1440 × 800 CSS pixels, using the local static server above. Generate a
synthetic input first, using a fresh output path in the repository root.

```sh
python3 schema_rehearsal.py run examples/request-v1.json --output keyboard-report.json
```

1. Open a fresh workspace. Press Tab to reach **Skip to content**, Enter
   to follow it and Tab to reach **Report file**.
2. Press Enter to open the file chooser. Select `keyboard-report.json`.
   Focus moved to **Evidence report**. Shift+Tab returned to **Clear**.
   Enter hid the report and left focus on **Clear**.
3. Press Shift+Tab and Space to load the illustrative demo. Focus moved
   to the report heading again. Press Tab to reach **Filter finding codes**.
   Typing `column_removed` left one of the three demo findings visible.
4. Press Shift+Tab, then Enter to clear the demo. Tab reached **Scenario**.
   Both viewport widths fit without horizontal page scrolling.

The test sent browser keystrokes and supplied the synthetic file through
the chooser event. Native file-picker navigation, assistive technologies
and other browsers were outside this check. No keyboard trap was observed
on this route. This is a maintainer regression check, not pilot feedback.

## Pilot gate

R09 is an experimental prototype, not a validated product decision. Recruit at least three candidate users from R03/R13. Have them triage the same passing, destructive and rollback reports with CLI and workspace, record completion time, interpretation errors, task completion and feedback, and obtain consent before recording observations. Advance the workspace only if evidence shows improved triage without worse interpretation accuracy. No pilot results are claimed.
