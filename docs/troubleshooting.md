# Troubleshooting

| Symptom | Action |
| --- | --- |
| Python command not found | Install Python 3.11+; on Windows try py -3 or python. |
| Script or fixture not found | Run from the extracted archive or repository root. |
| Exit 1 / findings | Inspect findings; evaluation completed. Do not treat as a runtime exception. |
| invalid_json / duplicate_key | Use valid UTF-8 JSON; remove duplicate fields, non-finite values and excessive nesting. |
| input_io | Use a readable regular file, not a FIFO, directory or symlink on POSIX. |
| input_too_large | Reduce the input; the v1 file limit is 2 MiB, live normalized requests 8192 bytes. |
| unsupported_version / invalid_request | Check the v1 request schema; do not add unknown keys or decimal forms to integer fields. |
| export_failed | Choose a new output filename in an existing directory on a local hard-link-capable filesystem. |
| execution_failed | Confirm Docker availability, pinned image, local context, available resources and supported fixture. |
| lock_measurement_incomplete | Rerun on an unloaded host; retain and investigate the original finding. |
| plan_mismatch | Review the changed migration bytes and regenerate the plan deliberately. |
| unsupported_sql | Only the documented internal synthetic SQL statements are accepted. |
| Browser rejects report | Import an individual v1 report, not a request, legacy report or integration envelope. |
| Regression comparison rejected | Use matching configurations and host metadata, clean revisions and non-smoke reports. |

## Recovery

If a run is interrupted, inspect containers on your trusted Docker host:

```sh
docker ps -a --filter name=schema-rehearsal-
```

Identify the exact container belonging to your own interrupted experiment. Remove only that container and its anonymous volumes if still present; do not remove unrelated containers. A normal run performs cleanup automatically. Do not retry against a production database or increase privileges to bypass a failed test.

If an output exists, preserve the original report, use a new filename and compare hashes using evidence_integrity.py. If a file was modified, restore it from a separately verified copy rather than trusting a new checksum.

For reproducible issues, include the exact commit, OS/Python/Docker versions, sanitized synthetic fixture, command, expected and actual exit status. Never attach production data, credentials or confidential identifiers. Report suspected security flaws privately via [SECURITY.md](../SECURITY.md).
