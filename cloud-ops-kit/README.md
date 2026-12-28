# Cloud Ops Kit — standalone

A requirements-first AI DevOps decision team for Claude Code and Codex. Supports AWS, GCP, Azure and hybrid designs; does not require AI Developer Kit. Use the same Ops files as the AI Developer Kit integration. No SDKs, cloud credentials, LLM keys or background service are bundled.

## Install into an existing project

Requirements: Python 3.9+ and Git. Extract the kit outside your project. Run from the extracted folder for the guided installer:

```sh
python3 install.py
```

Use Up/Down and Enter to navigate the same highlighted terminal menus as AI Developer Kit. Choose Install or configure, Upgrade stock templates, Check installation, or Configure Cloud Ops project memory. Choose the assistant and project folder. Preview, then explicitly apply reviewed changes before configuring memory. Q cancels; a non-interactive terminal retains the text prompts. The standalone version is shown with `python3 install.py --version`. For scripted installation:

```sh
python3 install.py /path/to/your/project --tool both
python3 install.py /path/to/your/project --tool both --apply
python3 install.py /path/to/your/project --tool both --check
```

Choose claude or codex instead of both to install only one tool's native skills and agents. Use py -3 on Windows. Preview before apply; the installer adds missing files only; differing Ops files stop the install. It preserves differing shared context and ignores no existing project files. Run check, review preserved context, ensure local run records are ignored, and review Git changes and tool permissions. No hooks, root instruction replacement, staging, deployment or remote update. To upgrade the previous Cloud Ops release, use `--upgrade` in preview, then `--upgrade --apply`; only files matching prior stock SHA-256 hashes are replaced. It will stop on customized files. Existing project memory stays untouched.

Open a fresh assistant session in the project root. Invoke `/ops-team` (Claude Code) or `$ops-team` (Codex); for example:

```text
$ops-team Start deploy-api. Understand my business requirements, budget,
runtime/code execution and approved cloud interactions. Compare at least
three feasible or evidenced infeasible architecture paths on performance,
availability and cost. Delegate independent roles, cross-review and
iterate. Follow least privilege. Do not provision or deploy anything.
```

Use `/ops-team` for Claude. Use the actual user's context and do not copy fake approvals from examples. If native named agent delegation is unavailable, run independent sessions with role packets and relay actual replies; disclose the gap rather than simulate agreement.

## Roles

The primary assistant coordinates 13 specialists: ops-business, ops-runtime, ops-architect, ops-network, ops-iam, ops-infrastructure, ops-platform, ops-release, ops-data, ops-observability, ops-sre, ops-finops, ops-verifier. Each specialist works in its own actual session, with native messaging or the local run-scoped mailbox (see [session collaboration](project/.ai/devops/references/collaboration.md)). Agents work from the same sanitized requirements, review alternatives independently, challenge peers and revise a candidate up to three rounds. Only explicitly assigned local IaC/CI scopes are writable; external changes require a separate authorized executor.

## Skills

| Skill | Purpose |
| --- | --- |
| ops-team | Full multi-agent Ops workflow |
| ops-discover | Business, constraints, budget and code execution mapping |
| ops-architecture | Multi-cloud alternatives and architecture decision |
| ops-iam | Least-privilege permission design |
| ops-iac | Infrastructure, networking and platform planning |
| ops-release | CI/CD, rollout and rollback |
| ops-observe | Metrics, logs, traces and SLO |
| ops-incident | Evidence-first incident investigation |
| ops-finops | Cost analysis under service constraints |
| ops-verify | Independent acceptance and change verification |

## Project memory

### Application and infrastructure in different locations

Cloud Ops treats the current Git checkout as the record root, not the only source. It asks the developer for exact approved application, IaC and CI/CD locations and revisions, and obtains business requirements and pricing/budget evidence from the actual responsible owners. Source records and unresolved questions block material discovery; no automatic access to other repositories. Run `python3 .ai/devops/ops.py questions <run-id>` after initializing a run. See [multi-root source discovery](project/.ai/devops/references/source-discovery.md). Existing run records without the source map must be revised or started anew; project memory stays intact.

Each checkout keeps an independent Git-ignored profile at .ai/devops/memory/project.json. Confirm project, owner, cloud provider(s), environment/account/region, budget, targets, hard constraints, verified facts and architecture decisions. An AWS-only profile excludes other clouds from every alternative, including rejected alternatives; never expand scope without a new explicit owner decision. See [project memory](project/.ai/devops/references/project-memory.md) for initialization and updates. After installation, configure through the five-step wizard. Choose providers using Space and Enter, register exact environment scopes with arrow-key menus, enter non-secret account aliases and regions, identify the actual owner approval and review the full profile before saving. Cancel is the default. On non-interactive terminals use the numbered/text prompts and type yes to confirm:

```sh
python3 .ai/devops/ops.py setup
python3 .ai/devops/ops.py memory-show
```

Or combine template installation and setup with `python3 install.py /path/to/project --apply --setup-ops`. Existing project memory is preserved. The non-interactive memory-init syntax remains available for automation (see the project memory guide).

Use actual values rather than example references. Profile changes invalidate earlier case reviews and approval; rebind via revise or start a new run. Memories are not cloud IAM or distributed across checkouts.

## Record and review

```sh
python3 .ai/devops/ops.py init deploy-api "Sanitized request" --environment staging
python3 .ai/devops/ops.py status deploy-api
python3 .ai/devops/ops.py packet deploy-api ops-runtime --phase discovery
python3 .ai/devops/ops.py check deploy-api --stage discovery
python3 .ai/devops/ops.py rank deploy-api
python3 .ai/devops/ops.py check deploy-api --stage selection
python3 .ai/devops/ops.py digest deploy-api
python3 .ai/devops/ops.py check deploy-api --stage review
```

Commands after discovery require completed, owner-confirmed record sections; the blank template intentionally blocks. Read [master workflow](project/.ai/workflows/ops-team.md), [record format](project/.ai/devops/references/record-format.md), [decision method](project/.ai/devops/references/decision-method.md), [least privilege](project/.ai/devops/references/least-privilege.md), [collaboration](project/.ai/devops/references/collaboration.md) and [provider mapping](project/.ai/devops/references/provider-paths.md).

Actual price/SLO/permission claims must be based on current evidence and scope. The checker validates records, rejects stale digests and calculates scores from supplied facts. It cannot authenticate sign-offs, prove facts, enforce cloud IAM or run deployment. Cloud actions stay outside the kit behind independently enforced scoped, short-lived identity, policy, artifact-bound approval, safe rollout and verification. Never share credentials, raw logs or customer data in a case.

## Project compatibility

The templates use the same relative Ops paths as the AI Developer Kit so avoid installing two different versions into one checkout. Existing project instructions, application code and CI files are not modified. The project context guide respects existing notes; commands are opt-in. Run records live under .ai/runs/ops-<id>/; project memory is under .ai/devops/memory/. Both must remain untracked. Use the full AI Developer Kit when development-agent workflows are also required.

## Testing

Run `python3 tests/test_standalone.py` to exercise the standalone installer and local record gate using synthetic data. Run `python3 tests/test_ops.py` for the remaining record-validation tests (standalone-adapted installer checks). No actual cloud operations or model calls take place.
