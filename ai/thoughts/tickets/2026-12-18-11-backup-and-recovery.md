# 11 — Restore a populated Cloud backup on a replacement cluster

## Outcome

A developer can demonstrate that supported backups recover Cloud's durable application state after loss of the original cluster.

## Requirements

- Start with a populated [local installation](2026-12-18-07-local-installer.md) and use the documented quiescence and backup procedures. Preserve matching PostgreSQL, encrypted Longhorn shared and history backups and required encryption material.
- Recover on a separately provisioned disposable cluster with fresh node identity and independently verified protections. Prevent concurrent writers. Do not rely on the original cluster serving data or recreate applications from fixtures.
- Reuse the application checks from Ticket 09 and exercise incomplete or inconsistent restore inputs. Confine sensitive backups and key material to protected storage.

## Acceptance criteria

- [ ] Evidence links a consistent backup set to the source installation. Recovery runs on a different cluster with verified storage and guard state before serving.
- [ ] The restored application, access grants, variables, history and confirmed publication match the backup point. The first post-recovery invocation returns the expected result without republishing or reading from the source.
- [ ] Missing or mismatched backup components or credentials prevent unsafe serving. Diagnostics identify the affected component without exposing protected data.
- [ ] Both clusters and temporary artifacts have explicit ownership and cleanup outcomes. Cleanup cannot delete unrelated backups or expose secrets. Local recovery remains distinct from release qualification.

## Context

Depends on Tickets 07 and 09. [Ticket 02](02-2026-12-18-cloud-installer-integration.md) includes a designated-site restore workflow. This requires executable local backup and recovery across independent environments, beyond pod replacement.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Correct recovery depends on consistent durable state, credential continuity and safe ownership across clusters.
- **Reassessment triggers:** Reassess if the full workflow already exists with executable coverage and only documentation remains.
