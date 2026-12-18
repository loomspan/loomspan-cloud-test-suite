# Cloud installer integration code review — Cycle 4

## Scope and Repository State

Reviewed the complete Ticket 02 working tree over main 8223d41 (Ticket 01, ahead of origin/main). No staged changes. Included tracked CLI, runner, Docker, journal and documentation changes, new build, release, guest, provisioning, verification, rehearsal, smoke and test files and the ticket, research and both plans. Excluded unrelated pending Ticket 03 edits and prior review documents. Cross-checked the sibling Cloud checkout at ad6619c including CLI, preflight, policy, workload and REST contracts.

## Findings

No actionable findings remain.

## Findings Resolved in This Context

### [P1] Reject changed network protection during attachment

- Location — `suite/cloud.py:335` before the fix, now `Target.network_policies` at line 328.
- Scenario — A valid installation gains a permissive policy in either namespace or loses or changes a managed ingress policy. The named engine egress policy remains intact.
- Impact — A read-only attach accepted an installation whose network controls had changed. Additional allow rules are additive.
- Evidence — All four new drift cases returned success before the fix. Cloud's initialize.go checkEnginePolicies rejects additional allowing policies and changed maintained specs. The read-only Check command does not perform that comparison.
- Fix — List both namespaces, require the four managed policies, reject extra traffic grants, retain the rendered egress comparison and bind a stable digest of managed specs to the original installation identity. The tests verify rejection before application requests. CLOUD.md documents the change.

## Acceptance-Criteria and Plan Conformance

| Criteria | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1, 12 | candidate, release, runner provenance and integrity | source selection, archive binding and retained checkout verification | implemented |
| 2, 8, 15 | inventory, profile opt-in, admin, installer and promote | inventory order, missing dependencies, hostname and probe diagnostics | implemented |
| 3–5 | health, attach, fresh, Application and reconcile | composition, identity, drift, mounts, publication and invocation cases | implemented |
| 6 | fault, audit, terminal | negative preflight, hidden prompt and fault recovery | implemented |
| 7, 9 | interruption, worker, maintenance and rollback | dedicated transitions, maintenance and platform cases | implemented |
| 10 | backup, restore, recovered | paired replacement, sidecars, trace and credential cases | implemented |
| 11 | private Report, cleanup, CLOUD.md | canaries, interruption, cleanup and retained guest evidence | implemented |
| 13–14 | local, virtual, guest, container build and ownership journal | capacity, isolation, scoped cleanup and recorded coexistence run | implemented |

## Active Project Guardrails

None recorded in design-lens.md. Used Ubuntu tooling. No existing target, production, publication, commit or sync operations.

## Open Questions and Assumptions

The trusted site operator supplies actual infrastructure measurements and exclusive leases. The successful standalone installation provides the reference ingress policy digest. Earlier identities lacking this digest fail closed.

## Verification Results

- PASS — `python3 -m unittest tests.test_cloud tests.test_local -q` before adding regression, 28 tests with one skip.
- FAIL then PASS — `python3 -m unittest tests.test_cloud.CloudTests.test_attach_rejects_weakened_protection -q` four pre-fix drift failures, all passed after correction.
- PASS — `python3 -m unittest discover -q` before and after correction, 46 passed and six opt-in skips.
- PASS — `git diff --check`.
- PASS — `git -C ../loomspan-cloud rev-parse HEAD` matched the revalidated checkout candidate 97b317593bfb96d9cce3ac693f3adca8. Independently loaded it with suite.candidate.select and compared its evidence with private guest report e4da667f0df5874311c35fe75ccb04bd. Sixteen local passes, cleanup destroyed, external prerequisites and dependent stages outstanding.
- NOT RUN — opt-in disposable fixtures and KVM were not repeated this cycle. Only the site health check changed. No authorized external site or published release is available.

## Residual Risks and Optional Developer Checks

Release qualification remains blocked on designated Auth and public controls, real fresh installation, smoke, reuse, fault, worker, maintenance, rollback and Gate 6 recovery runs across ingress and architecture variants. The current local report proves no successful public probe or deployment. Published mode has controlled coverage only.

## Disposition

fixes-applied. A fresh independent review is required.
