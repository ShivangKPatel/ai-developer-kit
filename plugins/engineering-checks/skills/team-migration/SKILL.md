---
name: team-migration
description: Plan compatible schema changes and a recovery rehearsal.
metadata:
  version: "1.0.0"
  category: database
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Plan compatible schema changes and a recovery rehearsal.

## Prerequisites

List readers, writers, engine version, retention rules and owner. Identify irreversible operations.

## Procedure

Separate additive schema, compatible application changes, resumable backfill and removal. Set a progress checkpoint and stop conditions. Model mixed old and new clients.

## Validation and limits

Rehearse interruption, restart and recovery against disposable fixtures. Compare counts, key uniqueness and null semantics. Never apply a live migration as part of this review.

## Handoff

Return stage owners, verification queries, stop signals and recovery steps.
