# team-ship

Prepare a PR handoff and release readiness assessment without publishing or deploying.

1. Confirm scope and target branch. Reconcile the change with acceptance criteria and check for unrelated files, sensitive data, generated artifacts and missing docs.

2. Inspect test results and CI status. Mark unknown checks explicitly. Identify required owners for changes to auth, data, dependencies or public interfaces.

3. Draft the handoff using .ai/templates/pr.md. Name the rollout signal, observation window, rollback trigger and responsible owner. For irreversible migrations describe recovery constraints.

4. Return ready for review or blocked, with reasons. Leave publishing, merging and release actions to an authorized step.
