---
name: team-browser
description: Run an independent browser QA pass and produce reproducible findings.
metadata:
  version: "1.0.0"
  category: quality
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Run an independent browser QA pass and produce reproducible findings.

## Prerequisites

Confirm the intended behavior, test URL, revision, synthetic account and permitted actions. Avoid customer data and irreversible live actions.

## Procedure

Trace one successful journey, an empty state, a validation failure and a retry. Check reload persistence and small screens. Record console and request failures with sensitive values removed. Keep review separate from fixes.

## Validation and limits

For each finding, reproduce in a clean state. Distinguish a regression from pre-existing behavior. Retest the original steps after fixes. Mark missing browser access blocked.

## Handoff

Return a case table with steps, expected, actual, evidence and PASS, FAIL or BLOCKED.
