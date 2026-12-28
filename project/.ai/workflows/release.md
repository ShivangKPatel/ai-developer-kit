# team-release

Assess release readiness, recovery and monitoring without deploying.

## Prerequisites

Identify the exact change, release owner, CI results, feature flags, data changes and rollback constraints.

## Procedure

Ask an independent reviewer to trace a high-impact failure. Compare old and new clients. Plan phased exposure, an observation window, an owner and a concrete stop threshold. Identify a safe recovery path if data cannot be reverted.

## Validation and limits

Confirm QA evidence matches the proposed revision. Check migrations, monitoring and rollback rehearsal. Fail closed on missing required evidence. Leave deployment and publishing to separately authorized steps.

## Handoff

Return READY FOR HUMAN REVIEW or BLOCKED with unresolved items and a short release note.
