# AI Developer Kit

Use the same eight development workflows in Claude Code and Codex. Plan a feature, reproduce a bug, measure a speedup or prepare a pull request. The kit includes three read-only agents, a PR template and an optional startup reminder.

[Read the developer guide in Notion](https://www.notion.so/43f6d57e797a80a59832fc3006d6563f) · [Browse the workflows](project/.ai/workflows/) · [Preview the PR template](project/.ai/templates/pr.md)

The Notion guide may require access. All setup instructions are included below.

## Install in a repository

Download the kit using **Code > Download ZIP** or clone the repository. Extract it outside your project. Open a terminal in the folder containing both installers. Run **one** command with Node.js 20+ or Python 3.9+. No packages to install.

**Node.js**
```sh
node install.mjs
```

**Python** (use `py -3 install.py` on Windows)
```sh
python3 install.py
```

1. Choose **1** for Claude Code, **2** for Codex or **3** for both.
2. Enter the path to an existing project folder.
3. Type `all` for starred notes, enter numbers such as `1,3,5`, or press Enter to keep your saved selection or automatic discovery. If there are no Markdown files, setup skips the picker.
4. Choose whether to include the optional startup reminder. Press Enter to skip it. Existing hooks stay in place.
5. Check the target folder and proposed files. Type **y** to install. Press Enter to cancel or type **q** at any prompt to quit.

Start a fresh session in the target project and [try your first workflow](#first-run). For a different selection, rerun the same installer. Changing tools adds missing files and leaves the previous tool's files in place.

### Scripted installation

For automation, choose `claude`, `codex` or `both` and supply the repository path. The first command previews changes. The second installs them. These commands include the startup reminder unless you add `--no-hooks`.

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

On Windows keep `node` or replace `python3` with `py -3`. For either installer, add `--no-hooks` to both commands unless your hook shell supports POSIX printf and quoting. The same flag works for teams that disallow hooks.

## Use your existing project instructions

The installers **preserve your project instructions**. Run a preview first. Lines starting with `+` show new files. A `preserve` line means a local file differs and stays intact. For example, a team with its own `CLAUDE.md`, `AGENTS.md`, `.ai/project.md` or hook settings can install the skills without merging those files. Existing settings keep their current hooks. No new hook is added to an existing settings file.

### What gets picked up

- **At install time**, the preview reports instruction paths, stack hints from common manifests and selected script names such as `test:unit` from package.json. It skips dependency and build directories listed in [discovery.json](discovery.json). It never runs project commands. Check the suggested scripts and package manager yourself.
- **When you invoke a new kit skill or agent**, it follows [the context guide](project/.ai/team-context.md). It checks the root and relevant package directories for `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `.claude/CLAUDE.md`, `AI-NOTE.md`, `AI-NOTES.md`, underscore variants, `CONVENTIONS.md`, `docs/architecture.md` and `docs/conventions.md`. Keep the rules in their original files. The assistant reads the current text on each task.
- **In a monorepo**, name the package in the task. A change under `apps/store` should use the root conventions and the store's own test rules. Rules from an unrelated sibling package stay out of scope. If relevant guidance conflicts, the assistant should identify the decision before editing.

These are instructions for the kit's skills and agents. Native instruction loading in ordinary chats depends on your tool. Existing root files are never patched to add imports.

### Select instructions from several folders

To open just the file picker with a preset tool and folder, choose one command below. Leave off `--apply` for a read-only preview.

```sh
node install.mjs both "/path/to/repository" --instructions select --apply
python3 install.py both "/path/to/repository" --instructions select --apply
```

The installer lists candidate Markdown files across the repository. For example:

```text
1 * AGENTS.md
2 * apps/store/AI-NOTES.md
3 * docs/architecture.md
4 - docs/team rules.md
```

- Type **all** to select all starred files. These match known instruction names. Other Markdown files stay out unless you pick them.
- Type **1,2,4** to select specific files, including custom names. Use the numbers shown for your project.
- Type **q** to cancel without writing. Empty or invalid responses also stop the install.

For automation, pass `--instructions all` to select all recognized notes without a prompt. Without a mode, the installer keeps your previous selection or uses automatic discovery. If the repository has no notes, omit the flag.

The kit saves paths in `.ai/team-selection.json`. Re-run the picker to replace that list or include newly added files. A nested note applies within its directory tree. Notes in a package's `docs/` or `.claude/` apply to that package. Root and root `docs/` notes apply across the project. Native instructions, `.ai/project.md` and explicitly registered project-wide files below still apply. The picker does not disable rules your assistant loads independently.

When selecting notes on an older installation, the installer updates the previous unmodified kit context guide to support selections. If it reports `preserve .ai/team-context.md`, merge the selection rule from [the current guide](project/.ai/team-context.md) into your customized version before relying on the picker.

### Register project-wide notes explicitly

For a project-wide Markdown file with another name, supply its path relative to the target repository. Use forward slashes. Pick one installer. Omit `--apply` for a preview.

```sh
node install.mjs both "/path/to/repository" --instructions "docs/team rules.md" --apply
python3 install.py both "/path/to/repository" --instructions "docs/team rules.md" --apply
```

Repeat `--instructions` for multiple files. The kit stores only paths in `.ai/team-sources/*.json`. Register trusted, non-sensitive files that teammates can access. If a file moves, remove its old registration and register the new path. Missing custom files, unsafe links and invalid destination paths stop installation before copying.

### Verify or upgrade

Use the same tool selection and `--no-hooks` choice as the install. Pick either command.

```sh
node install.mjs both "/path/to/repository" --check
python3 install.py both "/path/to/repository" --check
```

The check writes nothing. It returns a nonzero exit code for missing files, broken registrations, unsafe paths or differences in skills, agents or `.ai/team-context.md`. Expected differences in user instructions and hook settings are allowed. This checks the files on disk. To confirm what the assistant actually reads, start a fresh session and ask:

```text
/team-plan For apps/store, list the instruction files you used, one package-specific rule and the test command with its working directory. Flag conflicts. Do not edit files or run tests.
```

Use `$team-plan` in Codex. Substitute a real package and compare the answer with the files. If upgrading from an older kit, run the installer again with `--apply`. For each preserved skill or agent flagged by `--check`, compare the local copy with [the templates](project/). To keep custom behavior, add “First follow .ai/team-context.md” to the existing procedure. Customized files continue to show up for review. Until then, explicitly ask the assistant to follow `.ai/team-context.md` before using an older skill.

## Configure your project

1. Use `.ai/project.md` for verified commands, working directories, owners and performance budgets that your existing notes do not cover. Review the diff and share via your normal pull request process. To reverse a clean install, revert its dedicated commit. Preserve later team edits during removal.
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

**Read-only specialists** are optional. Explicitly ask for team-planner, team-reviewer or team-profiler with a narrow assignment. Supply a diff or benchmark report when needed. Example - “Use the team-reviewer subagent to check this attached diff for pagination regressions. Cite lines and give a reproducer.” If delegation is unavailable, run the equivalent skill in a fresh session with the same context.

## Practice scenarios

- **Bug fix** - “A cart containing two identical products loses both when I remove one. Reproduce with synthetic data, establish the intended quantity rule and add a regression test.” Use team-bugfix, then team-review with a fresh context. Verify quantities 0, 1 and 2.
- **Performance** - “Listing 100 orders is slow. Compare query counts for 1, 10 and 100 orders. Profile before editing. Preserve ordering and totals.” Use team-perf. Supply traces to team-profiler. Reject any improvement that changes results.
- **Team delivery** - “Add an optional status filter to the orders list. Preserve unfiltered results for older clients.” Use team-plan to agree on the API first. Assign backend and frontend owners separate files. Integrate once, run team-test and team-review, then team-ship. The PR draft stays local.

## Maintain one shared workflow

Edit `.ai/workflows/` once for both tools. Keep `AGENTS.md` concise. Claude imports it through `CLAUDE.md`. Each native skill points to the shared procedure. Agent definitions and hook settings use separate formats, so review both versions when changing those. For another tool, point its instructions to AGENTS.md and ask it to read a workflow by path. Native discovery for other tools is untested.

After a missed defect, save a sanitized example and the expected finding. Rerun the review workflow on that example and a known-good change before adopting new review rules. Track missed regressions and false positives together.

## Official references

[Claude skills](https://code.claude.com/docs/en/skills) · [Claude agents](https://code.claude.com/docs/en/sub-agents) · [Claude hooks](https://code.claude.com/docs/en/hooks) · [Claude memory](https://code.claude.com/docs/en/memory)

[Codex skills](https://developers.openai.com/codex/skills/) · [Codex agents](https://developers.openai.com/codex/subagents/) · [Codex hooks](https://developers.openai.com/codex/hooks/)
