# team-refactor

Simplify code while preserving existing behavior and interfaces.

## Prerequisites

1. Identify the maintenance problem and map consumers. Freeze observable behavior with characterization tests, including errors, ordering and side effects.

## Procedure

2. Choose a single simplification. Avoid new abstraction layers unless they remove demonstrated duplication or isolate a real boundary.

3. Change one seam at a time. Check compatibility and run characterization tests after each step. Keep behavior changes in a separate proposal.

## Validation and limits

Record one concrete complexity cost removed. Reject a change that only relocates complexity or increases public surface without evidence.

## Handoff

4. Compare the old and new public contract. Summarize what became simpler, any migration needs and unverified behavior.
