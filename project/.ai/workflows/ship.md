# team-ship

Prepare a PR handoff and release readiness assessment without publishing or deploying.

## Prerequisites

1. Confirm scope and target branch. Reconcile the change with acceptance criteria and check for unrelated files, sensitive data, generated artifacts and missing docs.

## Procedure

2. Inspect test results and CI status. Mark unknown checks explicitly. Identify required owners for changes to auth, data, dependencies or public interfaces.

3. Draft the handoff using .ai/templates/pr.md. Name the rollout signal, observation window, rollback trigger and responsible owner. For irreversible migrations describe recovery constraints.

## Validation and limits

For user-facing changes require a reproducible QA result against the same revision. If available use team-release. Keep CI, owner approval and recovery evidence separate. Missing required evidence blocks readiness.

## Handoff

4. Return ready for review or blocked, with reasons. Leave publishing, merging and release actions to an authorized step.
