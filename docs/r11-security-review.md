# R11 — Security hardening review

Baseline: R10 commit 0103f8698770de7c5609f0cc50f6ce1544499dcf, [CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/47995238488) and [CodeQL](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/47995238500) passed. This review covers the local R06–R10 execution boundaries; it is not independent penetration testing or a certification.

| ID | Finding / boundary | R11 treatment |
| --- | --- | --- |
| SEC-01 | Shared PostgreSQL superuser | Bootstrap only uses postgres; migration owner is non-superuser, reader has SELECT and schema usage only; public CREATE and TEMP privileges revoked. Live negative tests added. |
| SEC-02 | Container resource and privilege boundaries | Existing network, CPU, memory and PID limits retained; no-new-privileges, NET_RAW drop, swap limit and disabled Docker log driver added. Docker daemon remains trusted. |
| SEC-03 | Nonregular input / unbounded tree | Bounded regular-file reads, nonblocking POSIX open, final-component no-follow where supported, depth 64, node count 100000, finite numbers. Legacy CLI now uses strict v1 validation. |
| SEC-04 | Direct engine calls | Validate scenario and integer ranges before starting a container or interpolating synthetic SQL. |
| SEC-05 | Direct integration plans | Validate structure, ordered versions, fixed fixture, digest format, bounded entries and allowed scenarios before execution. CLI still requires rediscovery and reviewed plan equality. Direct API plans are trusted local input, not proof of file provenance. |
| SEC-06 | Report tampering | evidence_integrity.py hashes raw bytes and checks separately trusted SHA-256 digests. No signature or authenticity claim. |
| SEC-07 | Browser exhaustion / interpretation | Add node bound; existing CSP, safe text rendering, file size and depth limits retained. Contradictory lock bounds produce an incomplete-measurement finding. |
| SEC-08 | Operational supply chain | Pinned PostgreSQL digest recorded as optional container component in release SBOM; image package composition marked incomplete. |
| SEC-09 | Regression coverage | Add deterministic invalid-input mutations, cyclic API input, file and plan boundary tests, tamper detection, role-denial and checked-in ruleset tests. |
| SEC-10 | External assurance | Pending: image vulnerability and provenance verification, live GitHub ruleset enforcement check, independent security and user testing. |

## Verification

Run from the repository root:

```sh
python3 -m unittest discover -s tests -v
python3 scripts/check_dependencies.py
node --test tests/workspace.test.cjs
SR_RUN_POSTGRES=1 python3 -m unittest discover -s tests -v
```

The live suite requires the digest-pinned image and a trusted local Docker daemon. The required hosted CI already runs both the local and live suites. [R11 hosted CI](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/47997859811) and CodeQL passed; external assurance remains open. Checked-in ruleset tests verify desired configuration, not active remote enforcement. Verify [the live ruleset](https://github.com/Parsa-Emami/schema-rehearsal/rules/28073887) independently; never attempt destructive branch-protection probes against main.

## Evidence integrity

```sh
python3 evidence_integrity.py evidence.json
python3 evidence_integrity.py evidence.json --expect TRUSTED_LOWERCASE_SHA256
```

Exit 0 means computed or matched; 1 means mismatch; 2 means invalid input or read failure. Use a separately authenticated digest. A hash stored alongside attacker-controlled evidence does not authenticate it.

## Residual limitations and release gates

- The image is content-pinned, not independently signature-verified or vulnerability-scanned in R11. Obtain a package-level image SBOM and current scanner results before release; document the scanner/version, database age, image digest and unresolved findings.
- The checked-in release SBOM identifies the external image but is not a full inventory of its packages. Release attestations and actual delivery remain unverified.
- The isolated database still uses local trust authentication, only synthetic inputs, and a trusted host/Docker context. It is not a sandbox for arbitrary untrusted SQL or production databases.
- Parent directories, host filesystem and local callers must be trusted. No-follow is platform-dependent. The in-process API is not a hostile-process isolation boundary.
- No independent browser security audit, continuous coverage-guided fuzzing, or live branch protection probe was performed. The new deterministic mutation suite is regression coverage, not a comprehensive fuzz campaign.
- R09 pilot feedback, native migration-tool acceptance, R13 independent testing and R15 release gates remain open.
