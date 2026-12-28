---
name: team-bigquery
description: Investigate BigQuery query cost and runtime with scoped read-only evidence.
metadata:
  version: "1.0.0"
  category: google
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Investigate BigQuery query cost and runtime with scoped read-only evidence.

## Prerequisites

Confirm the approved Google Cloud project, region, budget and sanitized job metadata. Use the pinned google-bigquery reference only by explicit request.

## Procedure

Separate bytes processed, elapsed time and slot usage. Inspect partition filters, selected columns, repeated scans and join expansion. Compare one alternative with an authorized dry run or supplied job statistics. Never submit a paid job by default.

## Validation and limits

Compare output semantics, nulls, ordering and freshness. Distinguish estimates from observed results. Send infrastructure or billing changes to ops-team for approval.

## Handoff

Return a comparison table, assumptions and remaining validation needs.
