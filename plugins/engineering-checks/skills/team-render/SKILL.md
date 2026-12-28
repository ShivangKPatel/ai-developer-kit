---
name: team-render
description: Trace React or Next.js rendering slowness and validate a targeted change.
metadata:
  version: "1.0.0"
  category: frontend
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Trace React or Next.js rendering slowness and validate a targeted change.

## Prerequisites

Choose one slow interaction, a production-like build and a representative fixture. Record browser, route, cache and device settings.

## Procedure

Capture a trace. Separate server waiting, transferred bytes, hydration and repeated component commits. Identify one component and the reason it updated. Compare reducing client work with narrowing the invalidation boundary before changing code.

## Validation and limits

Replay the same interaction after one change. Compare commit count and duration, total time and transferred bytes. Confirm focus, loading and error states. Reject a faster stale UI.

## Handoff

Return the trace location, cause, before/after measurements and correctness checks.
