# 10 — Verify upgrades and safe rollback between Cloud builds

## Outcome

Developers can determine whether a candidate upgrades a populated installation safely before publishing a release.

## Requirements

- Select two distinct compatible Cloud builds A and B by revision and artifact identity. Allow builds from Git without publication. Install A locally, populate representative application, access, variable, history and publication state, then upgrade to B through supported workflows.
- Verify workload, policy and guard compatibility across transitions. Exercise a supported rollback or demonstrate the documented refusal of an unsafe rollback. Do not force incompatible schema or artifact combinations.
- Preserve recoverable state, report provenance and distinguish any simulated dependencies from release evidence.

## Acceptance criteria

- [ ] A repeatable disposable run proves A served a confirmed application before upgrading and B serves the same application and expected result afterward. Reused version labels cannot conceal identical or mismatched artifacts.
- [ ] Access controls, variables, pre-upgrade history, encrypted storage and protection survive the transition. Incompatible or mixed revisions fail safely.
- [ ] Successful rollback restores the expected A identities and behavior. Where unsupported, refusal leaves a demonstrably working, protected B deployment and documents the safe recovery path.
- [ ] Reports link both builds and transition outcomes without credentials. Cleanup leaves unrelated installations intact.

## Context

Depends on the local installer and persistence scenarios in Tickets 07–09. Reuse [Ticket 02](02-2026-12-18-cloud-installer-integration.md) maintenance evidence where compatible. Keep K3s-only upgrade results distinct from Cloud version changes.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Migration compatibility and rollback can affect persistent data and security boundaries.
- **Reassessment triggers:** Reassess if the full workflow already exists with executable coverage and only documentation remains.
