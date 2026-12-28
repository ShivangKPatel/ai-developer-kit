# team-review

Review a diff for actionable regressions without editing files.

## Prerequisites

1. Confirm the intended base and scope. Inspect the actual diff, surrounding callers, tests and requirements. Include relevant uncommitted files when requested. Stay read-only.

## Procedure

2. Trace a realistic failing input through changed lines. Check compatibility, permissions, data integrity, error handling, concurrency and expensive loops. Separate pre-existing issues from introduced regressions.

3. For each supported finding give severity, file and line, trigger, consequence and smallest useful test. Rank by impact. Omit style preferences handled by automation.

## Validation and limits

First check the proposed behavior against the ticket. Then inspect the diff for reachable failure paths. Give each claim a reproducer or mark it unverified. If this is a recurring issue, use team-retro when installed to test a rule on a known-good control.

## Handoff

4. If no findings are supported, say so and identify untested areas. Avoid repeating dismissed items without new evidence. Escalate disputed findings to the owner.
