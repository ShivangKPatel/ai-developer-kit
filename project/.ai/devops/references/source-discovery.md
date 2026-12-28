# Multi-root source discovery and developer intake

The checkout containing the Ops Kit is the coordinator's **record root**, not necessarily the location of every input. An application monorepo, multiple service repositories, a separate Terraform/CDK/Pulumi repository, pipeline repository, requirements tracker, architecture document or billing/pricing reference may all belong to one project. Never assume that the present working directory contains the entire system or that an unrelated checkout is part of it.

## Resolve locations before inspecting them

1. Load the current checkout's project memory and confirm the requested task/environment. Inspect the current authorized checkout and its relevant instructions read-only, not the user's entire filesystem. Recognize code/infra/pipeline references and gaps; treat external references as hints, not access grants.
2. Ask the developer to identify exact relevant application repo/folder(s), infrastructure repo/module(s), pipeline/artifact configuration, correct branches/commit revisions, environment mapping, and which locations may be read. Ask only for unresolved or changed material information. Explicitly distinguish existing infrastructure from greenfield design. Determine who owns business requirements and budget.
3. The developer can point to an approved local directory, authorize a specific connected repository or provide a sanitized revision-bound file/summary. Use the host's authorized read-only access, and obey each repo's own applicable instructions and scope. If a reference is not accessible, ask for the least additional access or sanitized evidence; never silently scan sibling/home folders, clone arbitrary repos, mount or move data, bypass permissions, read raw secret/state files, or execute unfamiliar code.
4. Map the separate sources to the actual deployed version: application commit → build/image/artifact → deployment pipeline → IaC module/manifest → environment/account/region and approved provider. Record relevant revisions and working-tree changes separately; folders with the same name are not proof of correspondence. No single Git commit represents multiple repositories.
5. Ask the business owner for outcomes, usage, data/compliance, acceptance, service targets and hard constraints; do not infer them from source code. Ask the budget owner/FinOps for monthly and one-time caps, currency, cost basis, approved billing summaries or commercial constraints. Use dated official pricing for the confirmed region and workload with clear assumptions (actual candidate prices come in comparison). A developer can provide evidence, but cannot approve commitments unless authorized by the responsible owner. Do not request credentials, raw invoices, state contents, private URLs, or unrestricted cloud access.
6. Consolidate real missing inputs in a single prioritized question batch instead of each agent separately interrupting the developer. Record source/owner, specific reason needed, status and genuine resolution references. Ask again only if an input remains material/unresolved or evidence changes. Pause material comparison, IaC proposals and approval until resolved; only qualified read-only advice with explicit gaps is allowed.

## Case record and questions

The coordinator records source_discovery under case.json. Include **every task-relevant** source, not just one source per domain. Required domains: application, infrastructure, delivery, business, pricing. Additional domains: data, network, security, operations. The locator is a sanitized, specific reference (repository alias plus bounded relative folder, or approved document/summary reference), not an instruction to access data. Keep actual access through the host; never put embedded tokens or secrets in a locator.

Each source records id, domain and status:

- verified: actual locator, immutable revision/version or dated evidence, access_ref (the real scope/reference granting access or developer-provided evidence), and evidence (what was observed and how it supports the task).
- missing or inaccessible: short request explaining what the developer/owner must provide. These statuses block material discovery even if another source for the same domain is verified.
- not_applicable: only when genuinely absent/not relevant, with evidence/reason and actual owner confirmation in access_ref. Business and pricing cannot be not_applicable. A greenfield infra or pipeline can be confirmed absent; missing access to an existing repository is not absence.

Example structure (illustrative only; replace with actual confirmed facts):

```json
{
  "confirmation_ref": "",
  "sources": [
    {"id":"api","domain":"application","status":"verified","locator":"app-repo:services/api","revision":"actual commit/version and relevant diff","access_ref":"actual approved read scope","evidence":"observed entrypoints and dependency files"},
    {"id":"iac","domain":"infrastructure","status":"inaccessible","request":"Provide read-only access to the actual staging IaC module and deployed revision"}
  ],
  "questions": [
    {"id":"Q1","recipient":"Developer","ask":"Which image tag maps the application release to staging?","status":"open","resolution_ref":""}
  ]
}
```

A developer/owner-confirmed source-map reference is required. Mark a question resolved only after an actual answer with resolution_ref; retain unresolved questions and material conflicts. Include verified business/price-basis sources as well as application/infra/delivery before the gate. Use the source record's IDs and revisions in runtime evidence, cost models and scoped agent packets.

From the coordinator checkout, after initializing a run:

```sh
python3 .ai/devops/ops.py questions deploy-api
python3 .ai/devops/ops.py check deploy-api --stage discovery
```

The questions command is read-only: it emits structured missing source, clarification, budget, service targets and runtime inputs. The checker validates record shape and requires evidence references but does not locate, open, authenticate or validate external files or verify actual prices. The agents must perform actual scoped verification and ask the human for missing information. Once new evidence changes the candidate, earlier reviews are stale; reconfirm after revise. An existing 1.2.1 case without the source record must be revised or reinitialized before it can pass discovery. Existing project memory is unchanged.

For repeat tasks, save stable sanitized source relationships as confirmed project memory facts (topic, finding, evidence) with the existing memory-set process. Do not infer access from memory; confirm accessibility and revisions each run. If an external source cannot be read, a revision-bound authorized summary may fulfill the corresponding evidence only if sufficient to support the task.
