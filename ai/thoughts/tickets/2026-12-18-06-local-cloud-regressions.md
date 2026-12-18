# 06 — Catch Cloud regressions with repeatable local end-to-end scenarios

## Outcome

Developers can verify application behavior, extension execution, access control and recovery together against a selected Cloud build before incurring the cost of connected QA.

## Requirements

- Use [authenticated scenario operations](2026-12-18-05-authenticated-scenarios.md) and the real local backend and guarded engine. Supply deterministic test packs and expected outputs without dependence on hosted services or model responses.
- Cover application creation and deletion, membership grants and revocation, publication updates and failures, extension invocation and recovery of the last confirmed publication after engine replacement.
- Reuse applicable [network protection checks](03-2026-12-18-outbound-network-qualification.md) with controlled local receivers. Preserve private-path incident handling and evidence boundaries. Run disruptive actions only in dedicated disposable environments.
- Support targeted, grouped and full selection. Preserve repeatability, isolation, sanitized evidence and explicit connected-only gaps.

## Acceptance criteria

- [ ] A local owner creates an application, publishes a deterministic pack and invokes an extension with the expected result. A confirmed update changes the result. A rejected update leaves the last confirmed result usable.
- [ ] A nonmember is denied a protected action, gains the expected access through membership and loses it on revocation. Deleting the owned application leaves unrelated applications usable.
- [ ] A replacement engine has a different identity and restores the confirmed publication. Its first successful invocation returns the expected result. Shared targets refuse disruptive execution.
- [ ] The applicable protected path is denied while its positive control succeeds. Unexpected private delivery stops affected testing. Missing public evidence remains a release gap.
- [ ] Targeted, grouped and full local runs can be repeated without hosted credentials or stale data. Reports tie outcomes to the selected build, application and publication, distinguish skips from failures and show scoped cleanup.

## Context

Depends on Tickets 04 and 05. The archived recovery scenario in the suite README records the intended observable result. Use current Cloud interfaces. Full Supabase, email and public connectivity qualification remain separate.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** The scenarios combine persistent state, membership changes, execution isolation and disruptive recovery across services.
- **Reassessment triggers:** Reassess if these workflows already have complete end-to-end coverage and only selection changes remain.
