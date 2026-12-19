# 08 — Diagnose failed installations and resume safely

## Outcome

A developer who encounters an installation failure can identify the failing prerequisite, correct it and safely retry without losing data or leaving a partially protected deployment.

## Requirements

- Exercise real installer failures on dedicated [Ticket 07](2026-12-18-07-local-installer.md) guests. Cover unavailable PostgreSQL, invalid database credentials, missing certificate issuer, insufficient storage, failed network protection, interrupted initialization, partial resource creation, conflicting existing resources and repeat initialization after success.
- Check operator-facing diagnostics for the affected stage, actionable cause and safe next action. Distinguish installer output from guidance supplied by the suite. Keep passwords, tokens and protected data private.
- Check the documented retry behavior for each state. Use identical inputs for interrupted bootstrap. Preserve established resource identities, credentials and application data when required. Refuse unsafe takeover and fail closed on missing protection.

## Acceptance criteria

- [ ] Each fault is independently reproducible and tied to its intended failure, with safe diagnostics and recovery guidance. An unrelated timeout or generic nonzero exit cannot satisfy a case.
- [ ] A real interruption after durable bootstrap leaves demonstrable partial state. A retry completes exactly one working installation with compatible resources, no duplicate bindings and successful authenticated invocation.
- [ ] Restoring the database, credentials, issuer, capacity or network prerequisite permits safe continuation or the documented recovery path. Failed preflight leaves no unprotected service or unexpected durable changes.
- [ ] Repeating initialization on a working deployment preserves confirmed data and follows the documented success or refusal contract. Incompatible resources are rejected unchanged.
- [ ] Reports distinguish expected faults, unexpected defects and unrun checks. Cleanup restores transient controls and removes only owned resources, including after interruption.

## Context

Depends on Ticket 07. [Ticket 02](02-2026-12-18-cloud-installer-integration.md) includes connected fault and administrator retry checks. This ticket covers the local installer and bootstrap itself. Do not relax installer guarantees to make a regression pass. Preserve evidence of Cloud defects separately from suite failures.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Interruption and partial state can cause destructive retries, credential loss or unprotected startup.
- **Reassessment triggers:** Reassess if the full workflow already exists with executable coverage and only documentation remains.
