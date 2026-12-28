---
name: team-query
description: Diagnose SQL, PostgreSQL or Prisma query latency using comparable evidence.
metadata:
  version: "1.0.0"
  category: database
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Diagnose SQL, PostgreSQL or Prisma query latency using comparable evidence.

## Prerequisites

Identify the slow request and capture representative input size, query count, returned rows and a baseline latency distribution. Use synthetic data in an approved test environment.

## Procedure

Compare 1, 10 and 100 parents. Inspect generated SQL and a read-only query plan. Distinguish repeated fetching from a full scan, lock wait or excessive transfer. Test one batching, projection or indexing hypothesis. Estimate write and storage impact before proposing a new index.

## Validation and limits

Repeat with identical input and cache state. Compare row IDs, ordering, totals, permissions and memory. Keep schema changes in a separately reviewed migration.

## Handoff

Return a workload table with units, plan observations and a keep, reject or inconclusive decision.
