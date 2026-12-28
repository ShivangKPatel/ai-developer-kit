# team-plan

Explore a repository and plan a feature or cross-package change before editing.

## Prerequisites

1. Trace one representative request from entry point through storage and back. Cite files and symbols. Read a neighboring test, repository conventions and decisions before proposing new structures.

## Procedure

2. Translate the request into observable examples, including failure behavior. List non-goals. Ask only about unresolved decisions that affect correctness, compatibility or cost.

3. Compare the simplest viable approach with one alternative. Identify API consumers, data changes, dependencies and rollback constraints.

## Validation and limits

Ask who benefits, which existing client could regress and what smaller change would deliver the same outcome. Distinguish a throwaway prototype from production work.

## Handoff

4. Return a short sequence of independently testable steps with a file scope, owner and acceptance check for each. Mark which steps can run independently. Stop at the plan.
