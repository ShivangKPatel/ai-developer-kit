# team-perf

Profile a slow path and validate a performance change against a repeatable baseline.

## Prerequisites

1. Define one metric, target, representative input and correctness guard. Record revision, environment, dataset size, concurrency, warmup, sample count and cache state.

## Procedure

2. Measure repeated baseline runs. Profile the hot path with project tooling. Distinguish compute, waiting, I/O and allocation costs. If profiling is unavailable, give a measurement plan and label hypotheses.

3. Change one cause at a time when authorized. Repeat the same workload and compare output equivalence, variance and a secondary metric such as memory or errors.

## Validation and limits

For repeated trials, use team-experiment if installed. Log rejected candidates as well as improvements. Never promote a result without a correctness control.

## Handoff

4. Report baseline, candidate, units, sample count and trade-offs. For a lower-is-better metric compute (baseline minus candidate) / baseline when baseline is positive. Treat changes within noise as inconclusive. Recommend keeping or rejecting the change.
