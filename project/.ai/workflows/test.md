# team-test

Design and run focused tests for changed behavior and missing coverage.

1. Map each acceptance criterion to a public behavior. Identify the cheapest level that can expose the failure, from unit to integration to browser.

2. Add a normal case and the highest-risk boundary or failure case. Use deterministic inputs and isolate clocks, network and external state. Avoid assertions on internal call order unless it is contractual.

3. Prove the test detects the intended failure on a controlled fixture or original implementation without altering others’ work. Run the focused suite and relevant broader checks.

4. Return a criterion-to-test mapping, actual results, flaky observations and gaps. Never weaken an assertion just to get a pass.
