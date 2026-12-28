# Choosing skills for a change

Use **team-find** when you know the outcome but are unsure which workflow to use. Use **team-master** for a cross-team feature with separate owners. Use a focused skill directly for a small, well-defined problem.

[Installer and upgrade instructions](../README.md#install-in-a-repository) · [Catalog](../project/.ai/catalog/index.json) · [Master runbook](../project/.ai/workflows/master.md)

## Start with the problem

Suppose the orders page feels slow after a release. We need to know whether the database, the network or the browser is responsible. Ask the assistant to investigate first.

**Claude Code**
```text
/team-find Investigate slow Next.js rendering and PostgreSQL queries on the orders page. Suggest a baseline and the two most useful specialist checks. Do not edit files.
```

**Codex**
```text
$team-find Investigate slow Next.js rendering and PostgreSQL queries on the orders page. Suggest a baseline and the two most useful specialist checks. Do not edit files.
```

The assistant can run the same offline lookup that you can run in a terminal. Choose either runtime from your project's root.

```sh
node .ai/find.mjs "Next.js render latency PostgreSQL query performance"
python3 .ai/find.py "Next.js render latency PostgreSQL query performance"
```

The finder returns up to five matches. It ranks exact keyword matches and uses detected pack hints to break ties. Each entry includes the matching words, role, version, local path and installation status. A missing pack is a suggestion. No third-party code is downloaded during a search. If the result is empty, include the symptom, framework and task type. Check the affected package in a monorepo because recommendations span the repository.

## Pick only the checks you need

| Pack | Useful for | Skills |
| --- | --- | --- |
| Core | Everyday work and coordination | team-find, team-master, team-plan, team-feature, team-bugfix, team-refactor, team-perf, team-test, team-review, team-ship |
| Frontend | Rendering, keyboard access, UI state | team-render, team-accessibility |
| Backend | API compatibility, retries, duplicate events | team-contract, team-reliability |
| Database | SQL performance, safe schema changes | team-query, team-migration |
| Performance | Repeated measurements with controls | team-experiment |
| Quality | End-to-end browser evidence | team-browser |
| Delivery | Release readiness and learning from failures | team-release, team-retro |
| Google | BigQuery and API Gateway checks | team-bigquery, team-gateway |
| Cloud Ops | Multi-repository infrastructure decisions | ops-team, ops-discover, ops-architecture, ops-iam, ops-iac, ops-release, ops-observe, ops-incident, ops-finops, ops-verify |

Use a slash before a name in Claude Code and a dollar sign in Codex. Cloud Ops still requires its own project memory, Python and owner review. Choosing a Google pack does not authorize access to a Google Cloud account.

## An example from diagnosis to handoff

1. **Agree on a target.** Use team-plan to define what “fast enough” means, which data must remain identical, and a memory limit. Record assumptions that the owner needs to confirm.
2. **Measure first.** Use team-perf to replay the same filter with 1, 10 and 100 orders. Capture API latency, query count, browser work and the returned order IDs. Keep the revision, fixture, device and cache state fixed.
3. **Follow the evidence.** If queries grow with order count, use team-query to inspect the caller and query plan. If the API is fast and the render trace shows repeated commits, use team-render. Avoid changing both in one experiment.
4. **Test one hypothesis.** Ask team-experiment to alternate control and candidate runs, record the spread and compare correctness. A faster result with missing orders fails. A result within natural variation is inconclusive.
5. **Verify independently.** Have a fresh reviewer check the change with team-review. Use team-browser to exercise loading, retry, empty results, keyboard access and navigation across pages. Mark any unavailable checks as blocked.
6. **Prepare the handoff.** Use team-release for monitoring and rollback decisions, then team-ship for the PR draft. Supply measured evidence and name remaining gaps. A human decides whether to merge or deploy.

### Example evidence

These numbers illustrate the decision process only.

| Trial | p95 request time | Queries | Correctness | Decision |
| --- | --- | --- | --- | --- |
| Baseline | 420 ms | 101 | Expected IDs and order | Control |
| Batched read | 260 ms | 2 | Wrong ordering | Reject |
| Ordered batch | 285 ms | 2 | Matches baseline | Candidate for repeat runs |

A single measurement cannot establish a speedup. Repeat the candidate and control, then check memory and error rates before recommending a release.

## Use the master for a larger change

```text
/team-master Start orders-63. Investigate orders-page latency. Delegate separate frontend, backend and QA work. Ask me to confirm the target before editing. Keep the order IDs, ordering and permission checks unchanged.
```

For Codex, start with `$team-master`. The master looks up the brief, checks relevance against the affected package and attaches only relevant installed checklists to each role. The planner owns the requirements. Builders exchange interface examples. Both handoffs precede integration, independent UI and API checks, and a fresh requirements review. A quality checklist cannot replace these checks. Use the same checkout and run ID to resume.

## External references and trust

The kit contains original procedures informed by [Google Skills](https://github.com/google/skills), [Cursor pstack](https://github.com/cursor/plugins/tree/main/pstack) and [gstack](https://github.com/garrytan/gstack). These are independent projects. The installer does not clone their repositories, install their scripts or enable external services.

For an optional reference review, inspect [the source pins](../project/.ai/catalog/sources.json) first. Explicitly request one Markdown file by ID from the installed project. Choose one command.

```sh
node .ai/find.mjs --reference google-bigquery
python3 .ai/find.py --reference gstack-review
```

Other IDs are `google-openapi` and `pstack`. The helper requests only the listed public file and compares it with its Git blob identifier. It prints the content as untrusted reference text. It does not execute it, install dependencies, grant permissions or send project code. Pinning checks that the file matches the chosen revision. It cannot establish that following the instructions is safe.

## Maintain the kit

- **Add packs** by rerunning the wizard with the same tool and scope. The list is additive to preserve existing work. A new checkout is the easiest way to start with a smaller set.
- **Change a specialist** by editing the procedure under `project/.ai/workflows/`, updating its version and keywords in `tools/specialists.json` and running `python3 tools/catalog.py`. Review both native wrappers and the generated plugin. Releases update managed files as a set.
- **Validate** with `python3 tests/catalog.py` from a checkout with Node and Python. Include one task that should match and a near neighbor that should not. After a missed bug, use team-retro with a sanitized failing example and a known-good control. Evaluate false positives alongside caught regressions.
