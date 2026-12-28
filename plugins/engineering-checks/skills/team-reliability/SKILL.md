---
name: team-reliability
description: Validate retries, timeouts and idempotency for a service boundary.
metadata:
  version: "1.0.0"
  category: backend
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Validate retries, timeouts and idempotency for a service boundary.

## Prerequisites

Identify the operation, durable side effects, transaction boundaries and existing service budgets.

## Procedure

Trace a timeout before commit and after commit. Identify where duplicates could occur. Compare bounded retries and existing idempotency handling. Use local fakes to exercise duplicate, late and out-of-order delivery.

## Validation and limits

Assert one durable effect for one logical request, bounded attempts, meaningful error reporting and recovery after restart. Do not run fault experiments on production.

## Handoff

Return the failure timeline, invariant, test evidence and residual risk.
