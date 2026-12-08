# R12 — Reproducible benchmark and performance evidence

The suite measures real local operations on synthetic data. It does not predict production migration performance. The legacy scripts/benchmark.py microbenchmark is retained.

## Run

Use Python 3.11+ from the repository root. The live mode additionally needs the prepared non-root PostgreSQL runtime and trusted local Docker daemon described in [R07](r07-rehearsal.md).

```sh
python3 benchmark_suite.py run --mode offline --iterations 30 --output /tmp/sr-offline.json
python3 benchmark_suite.py run --mode all --iterations 30 --repetitions 3 --output /tmp/sr-full.json
python3 benchmark_suite.py run --mode all --iterations 2 --repetitions 1 --smoke
```

Use fresh output paths outside the checkout. Smoke is a correctness check and is not eligible for regression comparisons. Non-smoke runs require at least 20 offline iterations and three live repetitions, bounded to 200 and 10 respectively. Each live repetition uses a fresh isolated container; Docker image preparation is excluded.

## Corpus

| Case | Size / workers | Expected evidence |
| --- | --- | --- |
| Offline small | 1 table × 8 columns | 3 findings |
| Offline medium | 40 tables × 16 columns | 81 findings |
| Offline large | 250 tables × 32 columns | 501 findings |
| Live additive | 100 rows/table, 1 worker | No findings |
| Live index | 10000 rows/table, 1 worker | No findings |
| Live concurrent additive | 10000 rows/table, 4 workers | No findings |
| Live destructive | 100 rows/table, 1 worker | Removed-column finding |
| Live rollback | 100 rows/table, 1 worker | Failed migration, restored baseline |

Offline fixtures are generated deterministically and hashed. Each operation checks expected findings; the full API path includes validation and report construction. Live trials require the expected outcome, successful worker baselines, observed lock contention and usable lock measurements. Fixed artificial lock hold is 2000 ms; query and hold budgets are 10000 ms. A failed correctness check fails the benchmark.

## Metrics

- Offline: core and full API wall time, Python process CPU time, operations per second, one separately traced Python allocation peak (not RSS). One untimed warm-up precedes each timing series.
- Live: fresh-container startup including role initialization, seed, rehearsal, cleanup and total duration; total excludes the separate cgroup measurement invocation. Migration latency includes the deliberately injected lock hold.
- Workload latency samples include Docker/psql startup and both read statements per invocation. Throughput counts completed invocations, including SQL errors, divided by the full concurrent observation interval; it is not SQL statements/second or production capacity.
- Lock hold/wait bounds, lock samples, query errors and raw per-trial query latencies are retained. Hold and wait values are conservative observational bounds rather than exact durations.
- Container CPU cumulative time and peak memory are read from cgroup v2 before cleanup; these include startup and synthetic workload. Unavailable counters are null, not zero. They are container measurements, not whole-host measurements.
- P50 uses median; P95/P99 use nearest rank. The report includes sample counts, min, max and mean. Three live repetitions are a minimum correctness/performance baseline; high percentiles with small samples are not statistically robust.
- Metadata includes commit, dirty checkout state, OS/kernel, architecture, Python, CPU model/count, visible RAM, Docker server version, PostgreSQL version and image digest. Host load and effective resource allocation can still vary.

## Regression comparison

```sh
python3 benchmark_suite.py compare /tmp/baseline.json /tmp/current.json --threshold-percent 25
```

Run both revisions with identical parameters on the same quiet, controlled host. Comparison rejects smoke reports, unknown revisions, dirty checkouts, mismatched machine metadata, modes, case identities, configurations or PostgreSQL versions. A finding requires both a relative increase above the specified threshold and an absolute increase above 0.1 ms (offline) or 50 ms (live). Selected gates are offline core/API median and API p95, and live total/migration median and workload p95. Exit 0 means no detected regression (not proof of identical performance), 1 means regression and 2 means invalid/incomparable input or execution failure. Reports are not authenticated. Retain a separately trusted digest if needed.

## CI and acceptance

The required Local tests job executes the full synthetic corpus with 20 offline iterations and three live repetitions per case, publishing actual JSON measurements in the job log. Shared GitHub runners are not stable benchmark hosts, so no cross-run timing threshold is enforced there. The tests cover percentile calculations, deterministic fixtures, regression classification, incompatible reports, cgroup counter handling and CLI export. Do not claim measured results until the relevant run succeeds. No speculative optimization was applied; profile a reproducible bottleneck before changing engine behavior.

R12 [hosted corpus passed](https://github.com/Parsa-Emami/schema-rehearsal/actions/runs/47998721246); see the [measured summary](evidence/r12-hosted-summary.json). Independent reproduction and controlled-host before/after comparison remain pending.

R15-CLOSURE-03 records actual local image ID, base and recipe hash; historical pre-promotion reports cannot be compared as identical runtime configurations.
