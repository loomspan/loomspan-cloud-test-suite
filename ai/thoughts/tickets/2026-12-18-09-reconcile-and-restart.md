# 09 — Preserve Cloud data through reconciliation and restarts

## Outcome

Developers can change a supported setting, repeat maintenance and restart their development machine with confidence that the installation remains usable and existing data survives.

## Requirements

- Start with a working installation created by [Ticket 07](2026-12-18-07-local-installer.md). Establish identifiable applications, membership, variables, confirmed publications, invocation results and execution history. Keep sensitive values private.
- Exercise repeated unchanged Reconcile, one observable supported configuration change through the documented settings workflow, backend and engine pod replacement, and a real restart of the disposable K3s guest machine. Preserve the normal protected startup path.
- Compare state and identities across transitions. Distinguish expected replacements from unnecessary restarts. Check recovery without republishing, reseeding or silently recreating persistent data.

## Acceptance criteria

- [ ] Repeated unchanged Reconcile succeeds without replacing healthy workloads or changing recorded storage, credential or application identities.
- [ ] A supported configuration change takes effect and persists across another reconcile and reboot. Other settings and existing data remain intact.
- [ ] Backend replacement, engine replacement and guest reboot each recover service and protected execution. New identities prove each requested restart occurred. The confirmed version returns the expected result on the first invocation after recovery.
- [ ] The same application, membership permissions, variables, publication and preexisting history remain verifiable after each transition. Failed readiness or state loss cannot count as a pass.
- [ ] Targeted and combined runs report transition evidence, skipped dependents and cleanup without exposing secrets. Only the owned disposable machine is restarted or destroyed.

## Context

Run after Tickets 07 and 08. Extend [Ticket 02's](02-2026-12-18-cloud-installer-integration.md) unchanged reconcile check and [Ticket 06's](2026-12-18-06-local-cloud-regressions.md) replacement assertions. Cross-version upgrades and replacement-cluster recovery are separate.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Configuration, persistence and protected recovery cross process, pod and machine lifetimes.
- **Reassessment triggers:** Reassess if the full workflow already exists with executable coverage and only documentation remains.
