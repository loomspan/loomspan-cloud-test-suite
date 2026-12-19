# 12 — Reuse verified development environments between test runs

## Outcome

Developers can avoid rebuilding the entire VM and infrastructure when a test only needs a clean installation or a healthy running Cloud instance.

## Requirements

- Support explicit starting states for a clean guest, prepared infrastructure without Cloud, and an installed Cloud environment. Retain named local environments across invocations and expose inspection, scoped reset and explicit destruction.
- Verify ownership, health, selected build and prerequisites before reuse. Respect scenario starting states and separate disruptive work. Prevent simultaneous conflicting use and quarantine dirty or uncertain environments.
- Preserve default disposable cleanup, isolation from a developer's own installation and private credentials. Report what was reused, reset, skipped or rebuilt and how to recover after interruption.

## Acceptance criteria

- [ ] A clean run proves provisioning. A prepared guest runs installation without redoing infrastructure. A retained installation executes independent scenarios without reinstalling Cloud. Identity evidence confirms which stages were reused.
- [ ] Reset removes only scenario-owned state, preserves unrelated applications and prevents stale results. An incompatible build, stale identity, failed reset or concurrent lease prevents unsafe reuse.
- [ ] Fresh-only and disruptive tests refuse incompatible shared state. Interrupted runs can be inspected and recovered safely. Destruction verifies ownership and leaves unrelated resources untouched.
- [ ] Documentation covers selection, retention costs, private state and cleanup. Reports distinguish reuse from fresh-install evidence and contain no credentials.

## Context

Extend [Ticket 01](01-2026-12-18-disposable-k3s-environments.md) and the guest lifecycle from Tickets 04 and 07. Use the reset and persistence guarantees of Tickets 05 and 09. This can precede upgrade and disaster recovery work.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Long-lived credentials, concurrent access and resource cleanup introduce lifecycle and ownership risks.
- **Reassessment triggers:** Reassess if the full workflow already exists with executable coverage and only documentation remains.
