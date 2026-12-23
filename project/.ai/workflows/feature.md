# team-feature

Implement an agreed feature in small testable increments.

1. Restate the user-visible contract and locate the nearest existing implementation. Resolve material ambiguity first.

2. Choose one end-to-end slice. Write a behavior test or a manual reproduction with expected output. Confirm the current gap.

3. Implement the smallest change using existing patterns. Cover empty inputs, error handling and relevant permission boundaries with synthetic fixtures. Keep compatibility with existing clients.

4. Run focused checks and integration tests. For UI work, exercise loading, success, error and keyboard paths. Review the diff for unrelated edits. Report acceptance criteria individually as verified, failed or untested.
