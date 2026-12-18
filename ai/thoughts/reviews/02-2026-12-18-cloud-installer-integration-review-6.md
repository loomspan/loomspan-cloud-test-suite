# Cloud installer integration Code Review — Cycle 6

## Scope and Repository State

Full 5-Step Pipeline. Reviewed tracked and untracked ticket 02 work on main at
8223d41. The index was empty. The commit ahead of origin/main is the prerequisite
fixture runner. Excluded the unrelated ticket 03 edit. Compared the CLI,
installer, manifests, backup procedure and REST contracts against the sibling
Cloud checkout at ad6619c. Reviewed ownership, cleanup on failure, bounded
execution, private input handling, report filtering and the guest isolation
boundary before comparing against both plans.

## Findings

### [P2] Accept quiesced backups with a read-only storage keepalive
- Location: `suite/rehearsal.py:160-161` before the fix.
- Scenario: The operator stops the writers as specified. The management
  namespace still contains the installer-managed storage keepalive.
- Impact: Both recovery workflows reject a consistent backup before restore.
- Evidence: Cloud's `platform/deploy/k3s/manifests/storage-keepalive.yaml`
  runs sleep with a read-only trace mount. Cloud's recovery instructions
  require stopping writers. The prior fixture returned no pods at all.
  Including the keepalive and a completed job reproduced the failure.
- Fix: Require an explicit empty writer list. Allow terminal pods and the
  single-container read-only management keepalive. Reject other active pods.

## Findings Resolved in This Context

Updated the backup checks, controlled recovery fixtures and operator contract.
Verified the positive path and refusal of a writable keepalive. No outstanding
actionable findings after rechecking the ticket changes.

## Acceptance-Criteria and Plan Conformance

Results describe the suite implementation. Live release evidence remains separate.

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1 provenance and privacy | candidate, release, report | source selection, canary checks | implemented |
| 2 prerequisites and role separation | inventory, admin, installer | inventory order, bare K3s | implemented |
| 3 safe reuse | pin, health, attach | attachment drift, trace and policy tests | implemented |
| 4 fresh installation | workflow, health, Application | controlled fresh and smoke, packaged Prepare and Check | implemented |
| 5 unchanged composition | reuse and reconcile | composed install and attach | implemented |
| 6 negative preflight | terminal, fault, audit | prompt, write and wrong-path injection, replacement recovery | implemented |
| 7 dedicated transitions | claim, interruptions, worker | dedicated transitions, UID swap | implemented |
| 8 common controls | set_profile, promote | local and public cases | implemented |
| 9 protected maintenance | maintenance, inventory | rollback, policy and architecture observations | implemented |
| 10 Gate 6 | backup, recovered | replacement and mismatched restore tests | implemented |
| 11 diagnostics | run_cloud, run_local, CLOUD.md | cleanup and persisted private reports | implemented |
| 12 source choice | candidate.select, Release | source selection, verified retained candidate | implemented |
| 13 local provisioning | Local, VirtualMachine | guest evidence, interruption tests | implemented |
| 14 coexistence | capacity, guest isolation and journal | capacity, isolation, scoped cleanup and retained guest evidence | implemented |
| 15 opt-in | local negative probe, profile validation | public hostname rejection, DNS diagnostic | implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The authorized operator must observe writer state throughout the backup.
The subsequent Kubernetes check cannot independently reconstruct that interval.

## Verification Results

- PASS — `python3 -m unittest tests.test_cloud tests.test_local` — 28 passed, one opt-in skip.
- PASS — `python3 -m unittest discover -v` — 47 passed, six opt-in skips before the change.
- FAIL — `python3 -m unittest tests.test_cloud.CloudTests.test_replacement_recovery` — reproduced before fixing.
- PASS — `python3 -m unittest tests.test_cloud.CloudTests.test_replacement_recovery tests.test_cloud.CloudTests.test_recovery_refuses_incomplete_or_mismatched_restore` — both passed after fixing.
- PASS — `python3 -m unittest discover` — 47 passed, six opt-in skips after fixing.
- PASS — `git diff HEAD --check`.
- PASS — `unshare -Urn env LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live_cloud tests.test_live -v` — five disposable K3s tests including candidate Prepare, retry, and blocked Check.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` — recovery-only fix. Inspected retained guest report e4da667f0df5874311c35fe75ccb04bd for this build, with 16 passing checks, two unmet prerequisites, three skipped dependents and destroyed allocation.

## Residual Risks and Optional Developer Checks

The published baseline, successful independent public controls, designated
Auth, full installation, reuse, failure injection, worker, upgrade, rollback,
native platform matrix and replacement recovery remain release blockers.
No designated or external targets were used. Controlled tests do not qualify Cloud.

## Disposition

fixes-applied
