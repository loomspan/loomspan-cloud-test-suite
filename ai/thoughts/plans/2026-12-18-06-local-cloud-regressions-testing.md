# Local Cloud regressions Testing Plan

## Change Summary

Exercise selected local checks via the authenticated guest. Prove executor dispatch and restoration separately from setup, access, receiver and cleanup outcomes.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Authorization | False denial or unrelated delete | Exact status and identity sequence, control survival |
| Publication | Failure masks stale version | Correlated receipts and exact dynamic results |
| Replacement | Wrong target or reused instance | Refusal before deletion and stable non-engine identities |
| Guard | Missing control or launch bypass | Manifest, marker, paired receiver logs and stop |
| Reporting | Leaks, stale state or false green | Private reports, sentinel scan, repeated selection and failure exits |

## Existing Coverage and Environment Constraints

`tests/test_scenarios.py` uses scripted responses and opt-in simulated model tests. `tests/test_authenticated.py` checks dispatch, manifests and lifetime. `tests/test_qualification.py` checks qualification separately. Use standard unittest, TemporaryDirectory, mock and existing locking. Default discovery stays offline. Live tests require authorized local Docker, /dev/kvm, capacity per suite/virtual.py, verified dependencies and images, Go, JDK 21, read-only sibling issuer source and pinned Boot compile dependencies. Use only a retained local offline candidate and disposable virtual disks. No host kubeconfig or hosted credentials.

## Failing Test First
- Name: `Tests.test_membership`
- Type: offline workflow contract
- Location: `tests/test_regressions.py`
- Arrange/Act/Assert: enter real Scenarios with a scripted guest transport, run membership, compare ordered owner/nonowner calls, reset and control identity.
- Expected pre-fix failure: missing scoped application entry point. Existing workflow proceeds from privacy directly to staging and cannot grant membership before reset. Keep new imports local so discovery still runs.

## Tests to Add or Update

All cases below live in `tests/test_regressions.py`.

### 1. `Tests.test_membership`
- Offline transport double. Assert fresh owner, nonowner 404, exact Manager PUT and empty 204, same app 200, encoded email DELETE 204, renewed denial, deleting then absent and control readable.
- Mutate role, status, identity, empty body, ambiguous creation, reset failure and authorization loss. No foreign delete or unsafe reuse. Preserve existing single-workflow tests.

### 2. `Tests.test_publication`
- Offline ZIP inspection and scripted API. Compare repeated bytes for fixed inputs and inspect executor/config, app root and absence of model settings. Assert successful A/B, distinct identifiers, rejected unknown executor, failed request lookup, serving B before and after invocation.
- Change one observation at a time including malformed validation, unrelated 422, receipt drift, duplicate current, wrong version, unchanged output, absent session and timeout. Expect failure with scoped reset. Check persisted report excludes injected response, exception, session, email and input sentinels.

### 3. `Tests.test_recovery`
- Offline fake lab and session. Assert no delete for shared, attached, stale, wrong-run or unverified targets. Verify one scoped replacement, unchanged guard entrypoint and selected image, read-only fixture, original args, claims and security settings. Verify stock launch unchanged. Reject missing compile prerequisites.
- Require fresh UID and instance, matched log IP, stable backend/database and issuer. Simulate stale logs, restart, timeout, changed claim, failed readiness and changed issuer. Check no republish. A wrong first success fails even if another result would match. Bound waits using mocks.

### 4. `Tests.test_network`
- Exercise real guest_checks.sockets with fake guest I/O and mocked Go build. Require positive echoes surrounding protected denials for TCP/UDP on both ports. Timeout needs continuous complete capture. Exercise dead control, listener restart, protected connect, echo and receiver-only delivery. Confirm incident persistence, skipped later actions and attempted teardown without external traffic.

### 5. `Tests.test_selection`
- Offline CLI and orchestration with temporary reports and fake provisioner. Verify exact order and membership for each single selector, both groups and all, repeated with fresh IDs. Reject missing, mixed, unknown or misplaced selectors and shared configuration before VM creation.
- Inject setup failure, interruption, reset and destroy errors. Require nonzero exit, distinct failure and blocked skips, no retained secrets, explicit connected gaps and no release credit. Success requires every selected check and cleanup.

### 6. `GuestLive.test_regressions`
- Opt-in integration following tests/test_scenarios.py GuestLive. Create private mode 0600 checkout selection with LOOMSPAN_CANDIDATE and sentinel kubeconfig. Run full selection in a fresh managed guest via the same dispatch. Verify report selection, candidate provenance, fixture digest, checks, reset, replacement, network capture, release gaps and VM destruction. Preserve sentinel. Exercise another fresh run for repeatability and compare run/app IDs. Use offline repeated selector matrix for all combinations.
- No intentional delivery, real fault injection outside the guest, external targets or publication. Report missing prerequisites honestly.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_regressions.Tests.test_membership -v`
- Related suite: `python3 -m unittest tests.test_regressions tests.test_scenarios tests.test_authenticated tests.test_local tests.test_qualification -v`
- Full safe suite: `python3 -m unittest discover -v` with live opt-ins unset.
- Authorized isolated integration: `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_regressions.GuestLive -v`. A skip provides no live evidence.

## Optional Developer Checks
- None.

## Exit Criteria
- [x] Observe focused red failure before adding the capability.
- [x] New cases, existing workflows and offline discovery pass.
- [x] Live reports prove the five mapped criteria with distinct identities and scoped cleanup. Record any missing proof separately.
- [x] Negative cases fail closed and ordinary discovery performs no live operations.
- [x] No connected credit, raw payloads or credentials appear. Optional observations remain nonblocking.

## Execution observations

The focused membership command above first failed with an AttributeError
for missing Scenarios.application, then passed after extracting the shared
lifetime. A separate offline compile test verifies both hashes, the candidate
Framework commit and the JAR directory entry required by Spring scanning.
Existing authenticated manifest coverage now calls Local.start_engine through
the lab double to exercise the extracted launch method.

Offline discovery passed 98 tests including 9 opt-in skips. The live command
above passed in 1552 seconds for reports `2881a1ed4620eb81e66be5befae56688`
and `658a7dd873ad953fbde703337e747c8c`. Each passed all four checks with
complete network captures, new launcher and JVM identities, matched B as
the first post-restore invocation, three scoped resets and destroyed cleanup.
The two guests had distinct cluster identities and six distinct application IDs.
The repeated single and grouped selector matrix ran offline. No connected
qualification was attempted.
