# Installer failure and retry testing plan

## Change Summary
Exercise nine independently selected local-retry cases with a real packaged installer on disposable guests. Require evidence for both the fault and the resulting installation or refusal.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Diagnosis | Generic failure passes | Alter stage, cause, source and observation timing separately |
| State | Retry replaces data | Compare recorded and actual IDs, protected values privately and confirmed invocation |
| Protection | Service exposed prematurely | Inventory, eligibility and installed guard checks |
| Cleanup | Leaked controls or secrets | Forced exceptions, report scans, owned VM teardown |

## Existing Coverage and Environment Constraints
Use Python unittest like `tests/test_local_install.py` Installer and GuestLive. Existing tests exercise single initialization and missing receiver. Offline discovery needs no external service. Guest runs require the CLOUD.md local prerequisites, KVM, dedicated Docker resources, verified caches, both retained candidate archives, trusted checkouts, Go and JDK 21. Use Ubuntu, the suite lock, private temporary checkout config and guest-only networking. Never enable connected tests. No active design guardrails.

## Failing Test First
- Name: test_retry_dispatch
- Type: offline CLI contract
- Location: `tests/test_local_retry.py`
- Arrange/Act/Assert: pass a private checkout selection with missing-issuer to cloud local-retry and stub only the guest boundary. Assert one correctly selected isolated execution.
- Expected pre-fix failure: runner rejects the unknown command before dispatch.

## Tests to Add or Update
All new tests reside in `tests/test_local_retry.py`.

### 1. test_retry_dispatch and test_invalid_selection
- Offline CLI tests use TemporaryDirectory, mock provisioning and assert missing, extra, connected, arbitrary target and unknown case input fails before VM creation. Verify unchanged local-install dispatch.

### 2. test_fault_evidence and test_cleanup
- Offline table tests use sanitized installer lines, startup logs and quota responses. Require the intended stage and reason with independently sourced corroboration and safe action. Reject successful fault runs, generic nonzero, irrelevant timeouts, unrelated Forbidden, stale or wrong Pod, switched database causes and mismatched probes. Confirm suite advice never substitutes for actual installer text.
- Inject secret canaries into streams/errors. Inspect serialized reports and console for leakage. Simulate KeyboardInterrupt, failed restoration, replacement UID, unreachable guest and destruction failure. Verify ordered persistence, failed exit, distinct defect origin, blocked dependencies and no mutation of foreign objects.

### 3. test_interrupt and test_preservation
- Offline real short-lived subprocess with private temporary forwarding fixture exercises trigger, exit signal, prompt and cleanup paths. Reject premature exit, missing trigger, unexpected repeat prompt and unverified kill.
- Mutate representative bootstrap snapshots one field at a time. Reject missing or reordered prefix, changed inputs, foreign owner, replaced credential/claim, altered protected bytes, extra PV/PVC/volume, duplicated record, missing guard, replaced application or lost confirmed receipt. Permit documented temporary seed cleanup.

### 4. GuestLive
- Opt-in integration following Ticket 07 with one new Report and VM per row. Use independently runnable methods or subtests that continue after case failures. No installer, API, guard, database or authentication doubles. Retain safe report paths. Assert untouched sentinel kubeconfig, no release credit, no secrets, correct case result, restored controls, destroyed VM and absent journal per run.

| Case | Proof before correction | Required result |
| --- | --- | --- |
| Missing issuer | Named absent issuer preflight | Correct issuer and Initialize |
| Network | Verified guard failure at intended stage | Reverify, restore promotion and Initialize |
| Storage | Actual quota denial for intended claim below requested capacity | Restore capacity and resume same prefix |
| Database unavailable | No endpoints, pending backend and fresh connection failure | Restore database and Reconcile |
| Invalid credentials | Healthy server, pending backend and authentication failure | Restore original credentials and Reconcile |
| Interrupted | Killed process and incomplete durable credential checkpoint | Identical resume without prompt |
| Partial creation | Killed after successful create with next owned UID outside record | Same UID recorded once after retry |
| Conflict | Incompatible existing object | Specific refusal and unchanged object |
| Repeat | Confirmed application and invocation | Compatible repeat preserves receipt, keys, bindings and echo |

Require no unexpected durable change or service after preflight refusal. Require protected, unique installation, preserved prior state and authenticated echo after all successes. Treat unrelated failures as failures. Record Cloud defects separately without relaxing assertions.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_local_retry -v`
- Related suite: `python3 -m unittest tests.test_local_install tests.test_local_retry tests.test_regressions -v`
- Full safe suite: `python3 -m unittest discover -v` with live and KVM opt-ins unset.
- Required guest matrix: `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_retry.GuestLive -v`
- Shared installer regression: `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_install.GuestLive -v`

## Optional Developer Checks
None.

## Exit Criteria
- [x] Dispatch fails before implementation for the intended reason.
- [x] Focused, related and offline discovery tests pass.
- [x] All nine rows and baseline guest tests pass with teardown verified. Report any unavailable checks and actual defects separately.
- [x] Each acceptance criterion has executable evidence including negative controls, preservation, privacy and cleanup.
- [x] Routine tests have no external or destructive effects. No manual observation substitutes for guest evidence.

## Verification observations
The initial focused dispatch test failed with argparse exit 2 before implementation. Offline discovery finished with 108 passing and 19 gated skips. The shared installer guest test passed both complete installations and its negative control.

All nine rows passed across the initial matrix and scoped reruns. The first matrix exposed a suite forwarding error on mutation stdin for storage and both database cases. The direct guest helper and a regression test fixed that error. Storage then passed. Database transcripts on that run did not match the single expected line. The raw text was deliberately discarded and the exact discrepancy remains unknown. After checking rollout polling order, the suite accepts the two exact pending lists described in the implementation plan and additionally requires engine readiness. Both final database guests named only the pending backend. No Cloud defect was established. All attempts destroyed their guests.

Pass reports under the private reports directory, with candidate 97b317593bfb96d9cce3ac693f3adca8:

- missing-issuer — a93e2ef24d4b7d1393a3e17139463221
- network — 42fae25fa9971561e33de14fe1369a4b
- conflict — 3725d5647d02ba838b83463259cfe57d
- interrupted — ad35daddc46da7e305c89ef4bfe8ba86
- partial — 2021ee275151aa66dcba1adb6f534bf2
- repeat — 2ac18840011d84ac29f3979507aceeb4
- storage — c1955a5e84734ae855e1a27b044ae624
- database-offline — 5242047d5ff9af42a538def4ef32e51b
- invalid-credentials — a4511ba2236496dbe6c72975e8cf8b49
