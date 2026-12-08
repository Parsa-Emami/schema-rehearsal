# Threat model

**Asset** Integrity of the evidence processed by SchemaRehearsal and confidentiality of any input retained by the operator.

| Boundary | Failure mode | Current control |
| --- | --- | --- |
| File to CLI | Oversized, malformed or ambiguous JSON | Size limit, rejects duplicate keys and handles invalid input without echoing raw input |
| Evaluator to report | Identifiers or evidence accidentally disclosed | Use synthetic fixtures, inspect output before sharing and keep results outside Git |
| GitHub Actions | Untrusted contributions or dependency drift | Read-only PR jobs, full-SHA action pins and no mandatory product secrets |
| Build to release | Substituted or incomplete artifacts | SHA-256 manifest, signed provenance and signed SBOM attestations in release workflow |

Run with synthetic data and ordinary user permissions. The prototype assumes the local fixture directory is controlled by its operator. Inputs provide observations and can omit evidence or misstate what happened; validation results do not establish provenance of input records. Real data connectors require a separate boundary review.

[R11 and the release checklist](../ROADMAP.md) track acceptance beyond these controls.

The experimental R07 runner accepts only fixed synthetic scenarios, not arbitrary SQL or production connections. It uses a trusted local Docker daemon and image, no published ports or host mounts, disabled container networking, bounded processes and cleanup. Docker privilege, image provenance and vulnerability review and abrupt process termination remain risks; see [R07 limitations](r07-rehearsal.md).
R07B rejects unknown, duplicate, oversized and out-of-range fixture fields; fixtures select fixed scenarios and bounded integer parameters only. The PostgreSQL image is digest-pinned. Independent image vulnerability and signature review remain release gates.

R08 bounds file reads, rejects duplicate keys and invalid request structures before execution, validates reports and suppresses raw exception details. Evidence export refuses existing destinations and publishes through a same-directory hard link; use a trusted output directory and inspect offline identifiers before sharing. The local Python API is not a network trust boundary.

R09 is a static client-side prototype with a restrictive CSP, bounded local file reads, duplicate-key rejection, text-only rendering and no telemetry or persistence. Imported reports are unauthenticated; use a trusted local origin for sensitive data. Browser and pilot acceptance remain pending.

R10 uses bounded no-follow file reads, a numeric versioned filename allowlist, exact supported SQL matching and raw SHA-256 plan comparison before execution. Imported SQL is not forwarded to PostgreSQL. A trusted parent path and Docker host remain assumptions; hashes are not signatures. Native external tool execution and arbitrary SQL remain out of scope.

R11 separates the bootstrap superuser, non-superuser schema owner and SELECT-only reader; adds container resource and privilege controls, regular-file and tree bounds, direct execution validation and raw evidence SHA-256 verification. See [R11 security review](r11-security-review.md) for limitations and pending external assurance.
