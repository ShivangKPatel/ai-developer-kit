# Project-scoped persistent memory

## Boundary and purpose

Each Git checkout has a separate, Git-ignored .ai/devops/memory/project.json. This is structured, long-lived project memory, not a model-provider chat history or central knowledge base. It holds a unique project ID, name, owner, revision, confirmed cloud providers, exact registered environment scopes, optional recurring and one-time budget ceilings, service targets and scoring weights, hard constraints, evidence-backed facts and confirmed architecture decisions. There is no global fallback or auto-merge across repositories. Same-checkout sessions reuse the profile; separate checkouts begin independently. Do not put credentials, tokens, customer data or raw logs in memory.

Use the saved project provider boundary, not a generic list of all cloud providers. An AWS-only project may compare EC2, ECS/Fargate, Lambda or EKS where workload evidence supports them; do not include GCP or Azure alternatives in the option matrix. If no in-scope design meets requirements, record BLOCKED and ask the owner. A multi-cloud design is allowed only when the owner explicitly confirms each provider and its environment-specific account/region. Do not automatically expand allowed clouds to chase lower costs.

## First use

Run from the Git root. First inspect project evidence read-only and confirm the actual owner, project name and permitted cloud(s). The interactive wizard is the simplest way to initialize memory:

```sh
python3 .ai/devops/ops.py setup
```

The interactive terminal wizard uses the same highlighted menu layout as the AI Developer Kit installer: Up/Down to navigate, Space to mark approved providers, Enter to choose, Q to cancel. It shows five steps: project and owner, approved providers, environment/account/region scopes, actual owner confirmation reference, and review. Choose an exact environment or Custom; enter account/project/subscription aliases and regions as text. Read the full profile preview and select **Save owner-confirmed project memory** (cancel is the default). On non-interactive terminals it retains the numbered/text prompt and type-yes confirmation. It never calls the cloud, overwrites existing memory, or invents budgets and service targets. Enter q or decline to cancel. Unconfirmed scope, budget and service targets must be resolved in discovery.

For automation, the existing non-interactive command remains available. Example below is illustrative, not an assumption about the user's account, cloud region or environment:

```sh
python3 .ai/devops/ops.py memory-init --project example-api --owner "Project owner" \
  --provider aws --environment staging --scope aws staging-account ap-south-1 \
  --reference "Actual owner scope confirmation reference"
python3 .ai/devops/ops.py memory-show
python3 .ai/devops/ops.py init deploy-api "Sanitized task" --environment staging
```

Repeat --provider for separately approved providers; repeat --scope PROVIDER ACCOUNT REGION for each approved scope in the initial environment. To start with provider-only memory, omit --environment and --scope; register the actual environment before material discovery passes. Use stable sanitized account/project/subscription aliases, with their mapping verified outside the kit. An unknown account/region does not authorize a wildcard. If a profile has one registered environment, init seeds it but the task's actual scope still requires confirmation. With several, choose --environment explicitly.

## Reuse and update

At each task start load memory-show. Confirm the source map per [multi-root source discovery](source-discovery.md). Keep stable, owner-confirmed sanitized repository/folder relationships in facts using memory-set; they are not access permissions and each run must verify the actual source revisions and accessibility. Ask the developer for missing external locations and relevant approved access; never import another checkout's memory. Use current source/infra evidence to confirm relevant facts and identify changes without reasking stable, confirmed details. Every task may narrow the approved provider/account/region but cannot widen it. Keep project-level hard bounds as strict as stored; case budgets may be tighter, SLOs stronger, custom constraints added. Do not weaken the profile's stored budget, targets, constraints or change its agreed weights without a new owner decision. If optional defaults are unknown, ask the owner; no invented facts. All agent packets carry the current memory snapshot and revision. Verify that architecture text, dependencies and action scopes declare every involved cloud.

To update, show the proposed changes to the owner and obtain explicit approval. Export a draft (temporary local and untracked; delete after use):
```sh
python3 .ai/devops/ops.py memory-show > /tmp/ops-profile-draft.json
```
Review and edit only the profile object in this draft. The printed digest is the expected-current digest; keep project ID/name/owner/revision intact. Each newly registered environment has this structure (synthetic illustration; substitute verified values):
```json
{
  "allowed_scopes": [
    {"provider":"aws","account":"staging-account","region":"ap-south-1","environment":"staging"}
  ],
  "budget": {"currency":"USD","basis":"Confirmed all-in recurring and migration cost","monthly_max":150,"one_time_max":100},
  "targets": {"p95_ms":500,"peak_rps":100,"availability_pct":99.9,"rto_minutes":60,"rpo_minutes":10},
  "weights": {"performance":30,"availability":40,"price":30},
  "constraints": [{"id":"HC1","description":"Only approved synthetic test data"}]
}
```
Budget, targets and weights may be null until confirmed; constraints may be empty. The profile's facts are `{"topic":"runtime","finding":"Confirmed backend runs as a stateless service","evidence":"source revision/verified path or owner reference"}`. Decisions are `{"decision":"Approved architecture or decision","rationale":"Why chosen","reference":"Actual owner decision reference"}`. Store only stable sanitized facts, include provenance, and supersede stale facts after verification; no automatic learning from untrusted input. Changes to provider list must be accompanied by appropriate environment scope changes.

Save using the actual owner and reference (replace the digest placeholder with the exact value displayed by memory-show):
```sh
python3 .ai/devops/ops.py memory-set /tmp/ops-profile-draft.json \
  --owner "Project owner" --reference "Actual owner approval reference" \
  --expected-digest "<digest from memory-show>"
```
Then delete the draft. Use a single coordinator to update memory; the digest checks for a stale draft. The local profile is not an authenticated record or IAM policy. An authorized actor with local write access can modify it. Git ignore protects against accidental staging, not force-add, other local readers, or sharing manually.

Each profile update increments revision and invalidates existing case gates and approvals in that checkout. Start a new run, or use `ops.py revise <run-id> "Confirmed project memory revision changed"`, which resets prior requirements/runtime evidence, options, exchanges, reviews and local approval on a memory change. Reconfirm them. At the round limit, start a newly evaluated run after the owner decision.

If migrating an older kit's run, initialize memory first, then start a fresh run or revise; do not manually paste the new profile into old approved case JSON. Installation does not create a real profile or overwrite saved project.json. Projects in other checkouts initialize independent profiles. If collaborating across machines, share only an explicitly approved sanitized profile using the organization’s normal process; initialize the target and re-confirm its actual account and constraints. Never silently copy project memory or approvals between projects.

## What it cannot do

Persistent memory is local to the checkout, not a distributed database. It doesn't monitor cloud state, detect semantic inaccuracies in free text, guarantee provider prices, authenticate the recorded owner, or authorize any cloud API call. The checker verifies structured scopes and revision binding; the independent verifier must check actual topology, permissions, pricing and code/plan evidence. Apply real IAM, organization policy and separately authorized deployment externally.
