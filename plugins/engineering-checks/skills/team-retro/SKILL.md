---
name: team-retro
description: Turn an escaped regression or noisy review into a repeatable evaluation.
metadata:
  version: "1.0.0"
  category: delivery
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Turn an escaped regression or noisy review into a repeatable evaluation.

## Prerequisites

Collect a sanitized failing example and a known-good near neighbor. Record expected reviewer behavior before changing the skill.

## Procedure

Identify the first missed signal, its owner and the cheapest reliable check. Prefer executable regression tests. Change one prompt or workflow rule at a time and replay both examples with fresh contexts.

## Validation and limits

Count missed defects, unsupported findings and review rounds. Reject rules that create harmful edits on clean changes. Keep uncertain cases for human review.

## Handoff

Return the minimal regression fixture, control, before/after results and an owner for follow-up.
