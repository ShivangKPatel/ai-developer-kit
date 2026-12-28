---
name: team-gateway
description: Check a Google Cloud API Gateway OpenAPI definition before release.
metadata:
  version: "1.0.0"
  category: google
  publisher: ai-developer-kit
---

Respect the project's existing instructions. Use only authorized local evidence.

Check a Google Cloud API Gateway OpenAPI definition before release.

## Prerequisites

Confirm the gateway product, OpenAPI version and client contract. Work from sanitized definitions. The pinned google-openapi reference is optional.

## Procedure

Trace each changed route to its backend. Check path translation, authentication intent, operation identifiers, quotas and version-specific extension support. Avoid printing credentials.

## Validation and limits

Validate the schema with existing local tools. Compare positive and negative synthetic fixtures against the contract. Do not publish configs or alter permissions.

## Handoff

Return affected routes, findings, validation output and release prerequisites.
