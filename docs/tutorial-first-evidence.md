# Tutorial: inspect a failing migration report locally

This offline tutorial requires Python 3.11+ and a checkout. Use a fresh working directory for output names. It uses synthetic data, no Docker or database connection. Follow [installation](getting-started.md).

```sh
python3 schema_rehearsal.py upgrade examples/finding.json --mode check --output request.json
python3 schema_rehearsal.py validate request.json
python3 schema_rehearsal.py run request.json --output evidence.json
```

The first two commands return 0. The final command intentionally returns 1 and writes a valid findings report. Inspect the removed orders.status column, the missing old-client requirement and supplied lock timing of 220 ms against 200 ms. These are supplied offline values, not measured lock durations.

Open the [experimental evidence workspace](https://parsa-emami.github.io/schema-rehearsal/workspace/) and import evidence.json. The static page parses locally; it does not execute SQL. Never import production or sensitive reports. The workspace is experimental; report friction through [community feedback](community.md).

Compare with the passing example:

```sh
python3 schema_rehearsal.py run examples/request-v1.json
```

Expected exit 0, no findings. See [CLI](cli.md), [live rehearsal](r07-rehearsal.md) and [evidence integrity](r11-security-review.md) for further exercises. Existing output paths are rejected; do not overwrite previous evidence.
