---
name: team-experiment
description: Compare optimization hypotheses against a reproducible performance budget.
metadata:
  version: "1.0.0"
  category: performance
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Compare optimization hypotheses against a reproducible performance budget.

## Prerequisites

Name the primary metric, minimum useful change, correctness invariant, secondary limits, environment and maximum experiment count.

## Procedure

Record repeated baseline runs and profile the dominant cost. Keep a control. Change one variable per trial, alternate baseline and candidate order and log failed ideas. Stop at the agreed target, time limit or when evidence is too noisy.

## Validation and limits

Compare matched samples, spread and secondary effects. Reject correctness failures. Label changes within run-to-run variation inconclusive. Do not discard unrelated edits or publish benchmarks without raw results.

## Handoff

Return a table of hypothesis, workload, baseline, candidate, spread, guard checks and decision. Include a reproduction command.
