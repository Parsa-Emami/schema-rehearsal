# Getting started

SchemaRehearsal is a local, experimental migration evidence tool. Start with the offline workflow; Docker is optional. There is no package registry installation, service account, HTTP API or production database connection.

## Install

Use Python 3.11 or newer and Git. Linux, Windows and macOS passed the R13 offline archive checks; live PostgreSQL acceptance was on Linux. The restricted migration adapter requires POSIX directory descriptor support. Use a local filesystem supporting hard links for report export.

```sh
git clone https://github.com/Parsa-Emami/schema-rehearsal.git
cd schema-rehearsal
python3 schema_rehearsal.py --version
```

On Windows use `py -3` or `python` instead of `python3`. Work from the checkout root. The latest main branch may not contain the development candidate until its pull request is merged. Alternatively, extract a verified release archive when one becomes available; no pip install is necessary. See [release verification](release.md).

## First evidence report

```sh
python3 schema_rehearsal.py run examples/request-v1.json
python3 schema_rehearsal.py upgrade examples/finding.json --mode check --output request.json
python3 schema_rehearsal.py validate request.json
python3 schema_rehearsal.py run request.json --output evidence.json
```

The first and second commands exit 0; validation exits 0; the final run deliberately exits 1. It reports a removed column, a missing old-client column and a supplied lock duration beyond budget. Exit 1 is a completed evaluation, not an execution failure. Use fresh output paths; existing files are not overwritten. Keep generated files outside version control.

## Live synthetic rehearsal

Acquire the digest-pinned PostgreSQL image using the command in [R07](r07-rehearsal.md). Docker must point to a trusted local daemon. The live engine starts an isolated temporary container, seeds two synthetic tables and runs fixed scenarios. Do not supply production data or arbitrary SQL.

```sh
python3 schema_rehearsal.py upgrade examples/rehearsal.json --mode rehearse --output live-request.json
python3 schema_rehearsal.py run live-request.json --output live-evidence.json
```

The fixture is additive; the expected result is exit 0 with both client probes passing. Lock observation may produce findings on a slow or overloaded host; do not suppress them.

## Inspect the evidence

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open http://127.0.0.1:8000/workspace/ and import the report. Use the trusted local copy for private evidence. The public GitHub Pages workspace is intended for synthetic examples only. The illustrative demo is fabricated, not a benchmark. Stop the server with Ctrl+C.

Next: [CLI reference](cli.md), [Python API](python-api.md), [migration integration](r10-integrations.md), [troubleshooting](troubleshooting.md).
