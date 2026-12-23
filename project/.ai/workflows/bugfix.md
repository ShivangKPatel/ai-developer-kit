# team-bugfix

Reproduce a defect, isolate its cause and prove the fix with a regression check.

1. Record expected and observed behavior, version, inputs and environment. Minimize the reproduction with synthetic data. If reproduction fails, report that and propose a discriminating diagnostic.

2. Trace the first point where state diverges. Compare two plausible causes and use a failing test or observation to distinguish them. Avoid speculative rewrites.

3. Save the failure as a regression test. Confirm it fails for the intended reason before applying a narrow fix.

4. Rerun the same case, a neighboring valid case and the affected suite. Report the root cause, evidence before and after, and any remaining uncertainty.
