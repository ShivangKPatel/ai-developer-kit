---
name: team-contract
description: Agree on a versioned API contract and verify both clients and servers.
metadata:
  version: "1.0.0"
  category: backend
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Agree on a versioned API contract and verify both clients and servers.

## Prerequisites

Read the current API definition, real callers, fixtures and backward compatibility rules.

## Procedure

Produce one success and one failure example. Specify null versus absent fields, defaults, status codes, permission rules, ordering and pagination. Assign one owner to shared types. Ask the owner to resolve disputed semantics before implementation.

## Validation and limits

Validate examples against the schema and exercise actual clients with a local server. Test an old client, empty collection, invalid value and boundary page. Reopen planning if an approved contract must change.

## Handoff

Return example payloads with synthetic values, compatibility risks, consumer and provider checks, and unresolved decisions.
