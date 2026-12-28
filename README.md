# AI Developer Kit

Find the right engineering checks for your project, coordinate a full-stack feature and review the result in Claude Code or Codex. Pick from 32 skills across nine packs.

[Quick start](#install-in-a-repository) · [Skill guide](docs/skill-guide.md) · [Multi-agent workflow](#coordinate-a-full-stack-feature) · [Cloud Ops](#cloud-ops-team) · [Notion](https://www.notion.so/43f6d57e797a80a59832fc3006d6563f)

**Try it after installation**

```text
/team-find Diagnose slow PostgreSQL queries on a Next.js orders page.
```

Use `$team-find` for Codex. The finder ranks matches locally and shows what is installed. It makes no network requests during search.

## Discover and install skills

The master consults the same catalog before dispatching specialists. For the example above, use `team-query` for database evidence and `team-render` to check the browser. Use `team-experiment` to compare the proposed fix against a baseline. A missing pack stays a suggestion until you choose to install it.

[Read the developer guide and worked example](docs/skill-guide.md) · [Browse the catalog](project/.ai/catalog/index.json) · [Review external source pins](project/.ai/catalog/sources.json)

**Version 1.3.0** combines a local catalog, repeatable performance experiments and independent QA and release checks. The procedures are original. Optional upstream references are pinned for read-only review. See [sources and trust](docs/skill-guide.md#external-references-and-trust).

| Installation | What you get |
| --- | --- |
| Full kit | Native skills, project instructions, agents, run records, optional hooks and selected packs |
| Engineering Checks plugin | Twelve standalone specialist checklists without project setup or orchestration |
| [Standalone Cloud Ops](cloud-ops-kit/README.md) | The existing separate Cloud Ops installer |

### Quick install with npx

With Node.js 20+, npm and Git, run the installer directly from the GitHub repository. Review the repository or pin a reviewed commit before running it. This command uses GitHub and does not require an npm registry release.

```sh
npx github:ShivangKPatel/ai-developer-kit
```

### Optional plugin

Choose one marketplace if you only need the 12 standalone checklists. Avoid installing duplicates alongside the full kit. The plugin does not include the master, A2A relay or Cloud Ops.

**Claude Code**
```sh
claude plugin marketplace add ShivangKPatel/ai-developer-kit
claude plugin install engineering-checks@ai-developer-kit
```

**Codex**
```sh
codex plugin marketplace add ShivangKPatel/ai-developer-kit
codex plugin add engineering-checks@ai-developer-kit
```

The plugin also includes a small read-only MCP stdio tool, `engineering_check`. The Claude plugin configuration points to it. For a manually configured client run `node /absolute/path/to/plugins/engineering-checks/server.mjs`. It returns one bundled checklist by name and accepts no arbitrary file paths. No cloud credentials or network connections are needed.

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

### Keyboard setup

Use an interactive terminal. **↑ / ↓** move through choices, **Enter** selects, and **Q** cancels before installation. In a file list, **Space** toggles a file and **A** toggles every file on the list. Review your selections before pressing Enter.

1. Choose **Install or configure**.
2. Choose **Team** or **Personal**, then **Claude Code**, **Codex** or **Both**.
3. Enter the path to your project folder. For Personal, use the root of an ordinary Git checkout.
4. Choose recommended packs, individual packs, all packs or core only. A star marks a recommendation based on project files and dependencies. Core is always included.
5. Keep saved choices or automatic discovery, select individual notes, or choose all recognized notes. The picker skips empty folders. A star marks a recognized filename. Selecting every listed file can also include unrelated Markdown.
6. Choose whether to add the optional startup reminder. Existing hook settings stay untouched.
7. Read the preview. Press Enter to open the confirmation menu, then choose **Apply reviewed changes**. The default is **Cancel without changes**.

Start a fresh session in the target project and [try your first workflow](#first-run). Terminals without interactive keyboard support get text prompts. Use the commands below for maintenance or automation.

### Choose who gets the files

| | Team | Personal |
| --- | --- | --- |
| Where files live | In the target project | In this local checkout |
| How Git treats them | Available to add and review, subject to repository ignore rules | New kit paths are added to the local Git exclude file |
| Who receives them | Teammates after you commit, push and they pull | People using this same checkout |
| Best for | Shared project conventions | Trying the kit before team adoption |

**Team:** Review `git status --short --untracked-files=all` including dotfolders. Make sure your repository does not ignore the intended kit files. Check for private notes, credentials and local settings. Commit the reviewed files including `.ai/kit-install.json` through your normal PR process. Teammates pull once and use their own assistant accounts and local trust settings. No installer stages, commits or pushes files.

**Personal:** Needs Git and a checkout with a real `.git` directory. For a brand-new folder, first run `git init` in that folder if you want it to be a Git repository. The installer uses exact paths in `.git/info/exclude`. It leaves existing project files and shared `.gitignore` alone. Local exclusions prevent ordinary staging, but do not protect secrets or prevent force-adding files. Check `git status --ignored`. Avoid switching scope in place. Use a separate clone for a different scope. On a project already set up in Team mode, use the shared setup.

**Already installed an older version?** Run Install or configure once to record the current setup. Only newly added files receive Personal exclusions. Older files that have already been shared stay shared. For a clean Personal trial use a fresh checkout.

### Maintenance

Run the same no-argument installer. Choose **Check installation**, **Show installed version** or **Update from GitHub**. Enter your project path. These actions read the tool and scope recorded in `.ai/kit-install.json`.

| Task | Node.js | Python |
| --- | --- | --- |
| Installer version | `node install.mjs --version` | `python3 install.py --version` |
| Project version | `node install.mjs --version ./app` | `python3 install.py --version ./app` |
| Health check | `node install.mjs --check ./app` | `python3 install.py --check ./app` |
| Preview updates | `node install.mjs --update ./app` | `python3 install.py --update ./app` |
| Apply updates | `node install.mjs --update ./app --apply` | `python3 install.py --update ./app --apply` |

Replace `./app` with your project path. Health checks are local and read-only. They report missing files, invalid note references, changed managed workflows and problems with Personal exclusions. A nonzero result means review is needed. A clean check does not verify the assistant's runtime permissions.

Updates use Git to fetch the latest `main` from this repository. The installer reads template data for known paths without executing downloaded code. It adds missing templates and updates managed files only when their contents still match the recorded baseline. It leaves edited files, existing project notes and hook settings alone. Review preserved differences manually. The recorded version identifies the template baseline, even when local overrides remain. For new installer code or newly introduced paths, download the latest full kit. Team maintainers should run updates on a branch and share them through a PR.

### Scripted installation

Fresh scripted installs include all packs by default. Use `--packs recommended`, `--packs core` or a comma-separated list. Saved packs carry forward through updates. Additional selections never delete existing packs.

```sh
node install.mjs both ./app --packs recommended --apply
python3 install.py both ./app --packs frontend,database,performance,quality --apply
```

For projects with a version record, download the current full kit and preview `node install.mjs --update-local ./app` or `python3 install.py --update-local ./app`. Repeat with `--apply` after review. Run the wizard again to add specific packs and verify with `--check ./app`. For unversioned projects use Install or configure.

Use `--scope team` (default for a new scripted install) or `--scope personal`. For automation, choose `claude`, `codex` or `both` and supply the repository path. The first command previews changes. The second installs them. These commands include the startup reminder unless you add `--no-hooks`.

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

## Coordinate a full-stack feature

Use this when multiple people or agents need to agree on an interface and verify the same feature. For a small change, pick a single skill from the [workflow list](#first-run).

After installation, open a fresh session at the Git root. Choose one prompt.

**Claude Code**

```text
/team-master Start orders-42. Add a status filter to orders. Delegate planning, both builders and QA to separate agents. Ask me about missing requirements before editing. Preserve the default ordering.
```

**Codex**

```text
$team-master Start orders-42. Add a status filter to orders. Delegate planning, both builders and QA to separate agents. Ask me about missing requirements before editing. Preserve the default ordering.
```

| Stage | Who acts | What unlocks the next stage |
| --- | --- | --- |
| Clarify | Master and planner | The developer approves observable criteria, the API contract and file ownership. |
| Build | Frontend and backend agents | Both report readiness with checks. They exchange examples using the local A2A relay. |
| Integrate | Master | A smoke test passes on the combined change. The runner records a fingerprint of Git-visible files. |
| Test | UI QA and API QA | Both report independent passing evidence for the same candidate. |
| Verify | Fresh planner session | Every approved criterion has implementation and test evidence. |
| Review | Developer | A human reviews the change and decides whether to publish. |

A failed check sends the work back for repair. A changed requirement returns it to planning. Both start a new round and invalidate earlier sign-offs. Reported evidence still needs human judgment. The runner checks ordering, coverage keys and file changes. It cannot authenticate the person behind a report or prove a test passed.

### Resume from another session

Use `/team-master Resume orders-42` or `$team-master Resume orders-42` in the **same checkout**. To inspect progress yourself, run one of these commands from the target project:

```sh
node .ai/team.mjs orders-42 status
python3 .ai/team.py orders-42 status
```

The master uses native agent tools to launch specialists with role-specific summaries. The local runner does not launch model processes on its own. If delegation is unavailable, use separate assistant sessions and pass the pending packets manually. Separate contexts share working files. Assign distinct write scopes and keep one coordinator. Run records under `.ai/runs/` are local and Git-ignored even in Team mode. They do not sync across devices. Never put secrets in a task or force-add the run directory.

### How A2A works

The master starts one local relay during the build. The two builders use `send` and `inbox` as described in the [master runbook](project/.ai/workflows/master.md). Each sender gets a delivery receipt. The other agent checks its inbox and responds. A delivery receipt does not count as approval.

The relay implements a limited [A2A 1.0 HTTP+JSON](https://a2a-protocol.org/latest/specification/) text exchange. It exposes an Agent Card at `/.well-known/agent-card.json` and handles authenticated `POST /message:send` with the run ID as context and sender, recipient and round in metadata. The CLI uses a per-listener bearer token. Keep the relay on loopback and stop it after the exchange. It is for trusted local sessions only. It does not provide remote hosting, authenticated role identities, streaming or a full A2A task service. If a host blocks local sockets, pause or agree to a manual handoff.

**Upgrading an earlier version?** Download the current full kit first. From the extracted folder, choose **Update from GitHub** in the new installer so it knows about the new files. Use **Install or configure** for unversioned projects. Review any preserved planner customizations against the current templates. Run **Check installation** and reopen your assistant.

## Cloud Ops team

Select the **cloud-ops** pack in guided setup to include this workflow.

### Application and infrastructure in different locations

Cloud Ops treats the current Git checkout as the record root, not the only source. It asks the developer for exact approved application, IaC and CI/CD locations and revisions, and obtains business requirements and pricing/budget evidence from the actual responsible owners. Source records and unresolved questions block material discovery; no automatic access to other repositories. Run `python3 .ai/devops/ops.py questions <run-id>` after initializing a run. See [multi-root source discovery](project/.ai/devops/references/source-discovery.md). Existing run records without the source map must be revised or started anew; project memory stays intact.

For an independently installable distribution containing only Cloud Ops, use the [standalone Cloud Ops Kit](cloud-ops-kit/README.md). Copy that folder outside the target project and run its installer; no AI Developer Kit files are required.

Cloud Ops extends the same project-context conventions to AWS, GCP, Azure and hybrid infrastructure. It is a **requirements-first decision and review workflow**, not an always-on cloud executor. It installs through the same installers and has no new hooks. For an existing recorded installation, use the reviewed local kit: `python3 install.py --update-local /path/to/project` then `python3 install.py --update-local /path/to/project --apply` (or the equivalent `node install.mjs` commands). This preserves the recorded scope, updates only unchanged stock files, and stops on customized Cloud Ops files rather than mixing versions. It does not fetch from GitHub. For fresh installations, run the matching installer in preview mode, then apply the reviewed changes. Existing customizations are preserved. Use Python 3.9+ and Git from the project root for the local Ops decision record.

- Claude Code: `/ops-team Start deploy-api. Understand business requirements, budget and application execution. Compare three paths and coordinate independent Ops agents. Do not deploy.`
- Codex: `$ops-team Start deploy-api. Understand business requirements, budget and application execution. Compare three paths and coordinate independent Ops agents. Do not deploy.`

The primary session coordinates 13 named specialists: business, runtime, architecture, networking, IAM/security, infrastructure/IaC, compute/platform, release, data/recovery, observability, SRE/incident, FinOps and independent verification. Each specialist works in its own actual session. The team uses native messaging or the scoped local mailbox (mail-open, mail-send, mail-inbox, mail-log) with coordinator-relayed replies for read-only roles. See [session collaboration](project/.ai/devops/references/collaboration.md). It does not use the fixed frontend/backend relay for Ops. Roles challenge the same candidate in up to three rounds.

| Gate | Output |
| --- | --- |
| Discovery | Owner-confirmed requirements, scope, monthly/one-time budget, service targets and code execution map |
| Comparison | At least three materially distinct paths; hard constraint filtering and weighted performance/availability/price ranking |
| Challenge | Scoped IAM matrix, peer questions/replies, independent reports, candidate digest and acceptance evidence |
| Handoff | Reviewed local IaC/CI proposal if requested, rollback, checks, owner decision and separately authorized external execution |

Focused skills (Claude `/`, Codex `$`): `ops-discover`, `ops-architecture`, `ops-iam`, `ops-iac`, `ops-release`, `ops-observe`, `ops-incident`, `ops-finops`, `ops-verify`. Use `ops-team` for material proposals and changes. No credential retrieval, cloud apply, deployment, IAM attachment or production mutation is provided by these skills.

First initialize persistent project memory with the actual owner, approved provider(s) and environment scope. In the guided installer menu select **Configure Cloud Ops project memory** after installing; or run `python3 install.py --setup-ops /path/to/project` (also `node install.mjs --setup-ops /path/to/project`). From within the installed project, run `python3 .ai/devops/ops.py setup`. The wizard uses the same arrow-key terminal UI as the main installer (Up/Down, Space for provider selection, Enter, Q). It explains each field, previews the full profile, defaults to cancellation, saves only after explicit confirmation, and never overwrites an existing profile. Text-only terminals retain the type-yes fallback. Unconfirmed budget and service targets remain blocked until discovery. See [project memory](project/.ai/devops/references/project-memory.md). AWS-only projects compare AWS-only paths; any provider or scope expansion requires explicit owner confirmation and a memory revision. Existing runs are invalidated when the profile changes. Run `python3 .ai/devops/ops.py init deploy-api "Sanitized task" --environment <registered-environment>`, then `python3 .ai/devops/ops.py status deploy-api` from a Git root. The record is local and ignored. See [Ops master workflow](project/.ai/workflows/ops-team.md), [record format](project/.ai/devops/references/record-format.md), [least privilege](project/.ai/devops/references/least-privilege.md) and [decision method](project/.ai/devops/references/decision-method.md). The checker enforces record shape, arithmetic and stale-digest rejection; it cannot authenticate reviewers, verify actual cloud IAM or authorize execution. The external executor must independently enforce least privilege and approval. Never put secrets in a run record.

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

### Verify the assistant sees your notes

After the [health check](#maintenance), start a fresh session and ask:

```text
/team-plan For apps/store, list the instruction files you used, one package-specific rule and the test command with its working directory. Flag conflicts. Do not edit files or run tests.
```

Use `$team-plan` in Codex. Substitute a real package and compare the answer with the files. If upgrading from an older kit, run the installer again with `--apply`. For each preserved skill or agent flagged by `--check`, compare the local copy with [the templates](project/). To keep custom behavior, add “First follow `.ai/team-context.md`” to the existing procedure. Customized files continue to show up for review. Until then, explicitly ask the assistant to follow `.ai/team-context.md` before using an older skill.

## Configure your project

1. Use `.ai/project.md` for verified commands, working directories, owners and performance budgets that your existing notes do not cover. Review the diff and share via your normal pull request process. To reverse a clean install, revert its dedicated commit. Preserve later team edits during removal.
2. Open a new local session from the repository root. Review requested project and hook trust before accepting. In Codex inspect `/hooks`. The optional startup hook emits static context only. It never tests code or blocks a merge. Keep required checks in CI.

## First run

In Claude Code enter `/team-plan Map the login flow and identify one missing test. Do not edit.` In Codex enter `$team-plan Map the login flow and identify one missing test. Do not edit.` Substitute a feature your repository has. Expect source paths, a test proposal and no changes. If skills are missing, restart from the root, check the installed hidden folders and project trust. You can always request the corresponding Markdown workflow directly.

| Use | Claude Code | Codex |
| --- | --- | --- |
| Find matching skills | /team-find | $team-find |
| Coordinate multiple agents | /team-master | $team-master |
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
