# AI Developer Kit

Use the same eight development workflows in Claude Code and Codex. Plan a feature, reproduce a bug, measure a speedup or prepare a pull request. The kit includes three read-only agents, a PR template and an optional startup reminder.

[Read the developer guide in Notion](https://www.notion.so/43f6d57e797a80a59832fc3006d6563f) · [Browse the workflows](project/.ai/workflows/) · [Preview the PR template](project/.ai/templates/pr.md)

The Notion guide may require access. All setup instructions are included below.

## Install in a repository

1. Clone this repository or select **Code → Download ZIP** and extract it outside your target project. Review the files under `project/`, including hidden folders. Open a terminal in the kit directory containing both installers.
2. Choose **either Node.js 20+ or Python 3.9+**. Both installers use only built-in modules and copy the same files. Replace the example path and choose `claude`, `codex` or `both`.
3. Use just one of the following blocks. Preview with the first command, then check the proposed paths before running the second.

**Node.js**

```sh
node install.mjs both "/path/to/repository"
node install.mjs both "/path/to/repository" --apply
```

**Python**

```sh
python3 install.py both "/path/to/repository"
python3 install.py both "/path/to/repository" --apply
```

On Windows keep `node` or replace `python3` with `py -3`. For either installer, add `--no-hooks` to both commands unless your hook shell supports POSIX printf and quoting. The same flag works for teams that disallow hooks. The installer skips identical files and stops before copying on a conflict. It never installs dependencies, commits files or edits user settings.

**Existing setup?** Compare reported paths with their counterparts under `project/`. Keep existing rules. Manually copy the missing files and merge the relevant instructions and SessionStart entries into existing files, preserving other settings. Skip the CLAUDE.md import if the same instructions already load. Avoid copying the enclosing project directory into your repo. For a fresh repository you can also copy its contents, including dotfolders, directly to the root.

### Configure your project

1. Edit `.ai/project.md` with verified commands, working directories, owners and performance budgets. Review the diff and share via your normal pull request process. To reverse a clean install, revert its dedicated commit. Preserve later team edits during removal.
2. Open a new local session from the repository root. Review requested project and hook trust before accepting. In Codex inspect `/hooks`. The optional startup hook emits static context only. It never tests code or blocks a merge. Keep required checks in CI.

## First run

In Claude Code enter `/team-plan Map the login flow and identify one missing test. Do not edit.` In Codex enter `$team-plan Map the login flow and identify one missing test. Do not edit.` Substitute a feature your repository has. Expect source paths, a test proposal and no changes. If skills are missing, restart from the root, check the installed hidden folders and project trust. You can always request the corresponding Markdown workflow directly.

| Use | Claude Code | Codex |
| --- | --- | --- |
| Investigate and plan | /team-plan | $team-plan |
| Implement a feature | /team-feature | $team-feature |
| Fix a defect | /team-bugfix | $team-bugfix |
| Simplify existing code | /team-refactor | $team-refactor |
| Measure performance | /team-perf | $team-perf |
| Improve coverage | /team-test | $team-test |
| Review a diff | /team-review | $team-review |
| Prepare a PR | /team-ship | $team-ship |

**Read-only specialists** are optional. Explicitly ask for team-planner, team-reviewer or team-profiler with a narrow assignment. Supply a diff or benchmark report when needed. Example — “Use the team-reviewer subagent to check this attached diff for pagination regressions. Cite lines and give a reproducer.” If delegation is unavailable, run the equivalent skill in a fresh session with the same context.

## Practice scenarios

- **Bug fix** — “A cart containing two identical products loses both when I remove one. Reproduce with synthetic data, establish the intended quantity rule and add a regression test.” Use team-bugfix, then team-review with a fresh context. Verify quantities 0, 1 and 2.
- **Performance** — “Listing 100 orders is slow. Compare query counts for 1, 10 and 100 orders. Profile before editing. Preserve ordering and totals.” Use team-perf. Supply traces to team-profiler. Reject any improvement that changes results.
- **Team delivery** — “Add an optional status filter to the orders list. Preserve unfiltered results for older clients.” Use team-plan to agree on the API first. Assign backend and frontend owners separate files. Integrate once, run team-test and team-review, then team-ship. The PR draft stays local.

## Maintain one shared workflow

Edit `.ai/workflows/` once for both tools. Keep `AGENTS.md` concise. Claude imports it through `CLAUDE.md`. Each native skill points to the shared procedure. Agent definitions and hook settings use separate formats, so review both versions when changing those. For another tool, point its instructions to AGENTS.md and ask it to read a workflow by path. Native discovery for other tools is untested.

After a missed defect, save a sanitized example and the expected finding. Rerun the review workflow on that example and a known-good change before adopting new review rules. Track missed regressions and false positives together.

## Official references

[Claude skills](https://code.claude.com/docs/en/skills) · [Claude agents](https://code.claude.com/docs/en/sub-agents) · [Claude hooks](https://code.claude.com/docs/en/hooks) · [Claude memory](https://code.claude.com/docs/en/memory)

[Codex skills](https://developers.openai.com/codex/skills/) · [Codex agents](https://developers.openai.com/codex/subagents/) · [Codex hooks](https://developers.openai.com/codex/hooks/)
