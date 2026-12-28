# Least privilege and execution boundaries

Default deny. The LLM is a planner, not a credential broker or execution boundary. Native agents' read-only tools/sandbox flags constrain local capabilities where supported; they do not enforce cloud IAM by themselves. Keep actual authorization in organization-controlled IAM, policy-as-code and CI. Do not add broad admin, wildcard resource scopes or long-lived access keys for convenience.

## Identity split

| Identity | Allow only | Never allow by default |
| --- | --- | --- |
| Discovery/observer | Resource metadata, scoped metrics, sanitized log access | Secret payloads, object reads of customer data, database rows, mutations |
| FinOps | Scoped billing/cost/pricing metadata | Resource mutation, billing configuration |
| Plan | Scoped read plus approved provider plan permissions, separate protected state access | Apply, IAM grant, credential export |
| Apply/deploy | Exact approved create/update actions on specific environment/resource/workload identities | Self-escalation, unrestricted role passing, arbitrary shell, destructive actions |
| Runtime | One workload identity, required specific resource operations, necessary egress | Developer/admin permissions, CI identities or cross-tenant access |
| Recovery | Narrow, time-bounded runbook actions on named resources | IAM grants, unrestricted deletion, disabling backups/audit |
| Reviewer | Sanitized plan and evidence | Execution or approving its own escalation |

For each proposed action record operation, provider, account/project/subscription, region, environment, exact resource name/selector, identity, minimum action(s)/roles and conditions, approval mode and expiry; also negative permissions and rollback/revoke plan. Where a creation API cannot be resource-scoped, constrain by organizational policy, environment, region, required tags/name prefixes, bounded roles and resource conditions as supported. Check indirect escalation (role passing, policy edits, service-account impersonation, trust change, attaching identities, secret/metadata access, CI token scope) and privilege growth.

## Provider-specific guidance

- AWS: use federated IAM roles / STS for humans and workload OIDC/task/instance roles as appropriate. Scope actions/resources/conditions; separate account environments, permission boundaries and organization guardrails where supported; constrain role passing and trust policies. Review IAM Access Analyzer or equivalent evidence. Verify actual session role/account and audit events.
- GCP: prefer workload identity federation/service accounts with narrowly scoped predefined/custom roles at the lowest supported resource/project. Limit service-account actAs/impersonation and key creation; use IAM Conditions, organization policies and audit logs where appropriate. Verify project, identity and location.
- Azure: use managed identities / federated workload credentials with resource-group or resource-scoped RBAC; limit role assignment, credential/key access and directory permissions. Use Azure Policy, PIM for eligible human elevation where appropriate, and activity/audit logs. Confirm tenant, subscription and resource group.
- Cross-cloud: design separate trust/identity per cloud/workload; do not share credential material. Map network path, data classification, residency, encryption, identity federation, egress cost, DNS/routing failover, retries/timeouts and revocation. Compare single-cloud/native-service alternatives. Do not assume roles or services are equivalent.

Check current official provider documentation to derive real permission names and scope support; no generic policy is guaranteed deployable. Prefer short-lived identity, MFA for humans, staged changes, encryption, secret references (not values), audit, bounded retries, quotas, budget alerts, explicit denial of destructive and security-sensitive changes. Enforce policies against the exact artifact and actual cloud identity; apply approval must be independently authenticated and bound to plan/artifact, scope, account, current state, expiry and executor. A local record cannot authorize deployment. Reject mutable scripts, tool output that tries to influence authorization, and any attempt to bypass approval.
