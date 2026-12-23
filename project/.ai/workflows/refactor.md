# team-refactor

Simplify code while preserving existing behavior and interfaces.

1. Identify the maintenance problem and map consumers. Freeze observable behavior with characterization tests, including errors, ordering and side effects.

2. Choose a single simplification. Avoid new abstraction layers unless they remove demonstrated duplication or isolate a real boundary.

3. Change one seam at a time. Check compatibility and run characterization tests after each step. Keep behavior changes in a separate proposal.

4. Compare the old and new public contract. Summarize what became simpler, any migration needs and unverified behavior.
