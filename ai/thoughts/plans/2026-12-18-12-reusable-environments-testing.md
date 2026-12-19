# Reusable local Cloud environments Testing Plan

## Change Summary
Verify strict named KVM transitions, independently authenticated scenarios, durable failure isolation and ownership-checked cleanup against the companion implementation plan. No active design-lens guardrails.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Lease and persistence | concurrent or abandoned operation | lock contention and reloaded partial journals |
| Checkpoints | stale guest, build or installed credentials | one-field drift matrix and live identity continuity |
| Application reset | deleting controls or reusing stale results | request traces, independent IDs and interrupted deletion |
| Cleanup and privacy | foreign resources or secrets exposed | replacement fixtures, sentinel files, output scans |

## Existing Coverage and Environment Constraints
README uses Python unittest discovery. Existing tests/test_environment.py exercises flock and Docker replacement, tests/test_local_install.py exercises disposable installation and health, tests/test_scenarios.py supplies a two-owner Cloud fake and reset checks. None exercise retained guest transitions across processes. Keep opt-in variables unset offline. Live requires Ubuntu x86_64 with local Docker, /dev/kvm, capacity and verified cached images per CLOUD.md, local Go and fixture toolchains, read-only sibling sources and validated retained checkout candidate. No external site, user cluster, real credentials or host disk operations.

## Failing Test First
- Name: `Lifecycle.test_create_clean`
- Type: offline CLI contract
- Location: `tests/test_reusable.py`
- Arrange/Act/Assert: patch HOME to a temporary directory, supply private checkout config and mock candidate, capacity and VM operations. Invoke main with guest create and a fresh name. Expect zero, one provision, persisted clean identity and no destroy or installer.
- Expected pre-fix failure: parser rejects guest with SystemExit 2. Run before adding production support.

## Tests to Add or Update

### 1. Lifecycle.test_create_clean and test_selection
Offline in `tests/test_reusable.py`. Extend first test with duplicate name, wrong checkpoint, missing/duplicate/extra options, invalid name, external source, arbitrary IDs, recovery, network, isolation, all, retry, maintenance and upgrade. Cover direct dispatch bypass attempts and generic commands aimed at retained state. Assert no guest mutations and masked rejected values. Preserve existing disposable success/failure cleanup tests.

### 2. Lifecycle.test_lease_and_recovery and test_destroy
Offline in `tests/test_reusable.py`. Hold real temporary-root flock during second invocation and assert no writes. Inject KeyboardInterrupt and simulate death by reopening persisted busy, partial, dirty and cleanup-pending records. Inspection stays safe, reuse blocked. Fake Docker listings/inspect like test_environment. Reject external, mismatched scope/name/resource ID, unsafe files, foreign or tagged images and replacements without removing them. Test stopped owned guest, missing resources and retry after failure. Check unrelated journals/resources survive and successful cleanup removes private state.

### 3. Lifecycle.test_transitions and test_drift
Offline in `tests/test_reusable.py`. Reopen the journal and recreate temporary work for each action with instrumented fixture stages and synthetic build evidence. Assert clean → Check → proof → independent runs, exact stage order/count, regenerated private inputs and derived image references. Inject candidate/receipt mismatch, changed boot/cluster/node, unhealthy dependencies, preexisting installation, issuer/guard/profile drift, failed Check, changed installation/engine, credential mismatch and wrong control. Verify no later mutations or silent rebasing. Missing required actions and skipped requested checks fail reports.

### 4. Lifecycle.test_reset and test_private_evidence
Offline in `tests/test_reusable.py`. Use tests.test_scenarios.Cloud and short mocked polling. Exercise independent slugs, successful cleanup, failure mid-case, lost create reply, existing/malformed ownership, deletion timeout, already deleting/absent, interrupted confirmed reset and mismatched installation. Inspect persisted intent at transport calls. Assert DELETE only for confirmed owned app, both controls survive, clean reset idempotent, uncertainty blocks next run, and retry cannot clear other failures. Check fresh reports, stage dispositions, no release credit, private modes and absence of secret canaries in stdout, stderr, inspection and reports including exception paths.

### 5. GuestLive.test_reuse
Gated integration in `tests/test_reusable.py`. Follow test_local_install.GuestLive selection and KUBECONFIG sentinel. Use unique fresh name and mode 0600 config. Launch separate python3 -m suite processes without holding a parent lock. Create, inspect, prepare, install, run membership then publication, reset and inspect. Assert distinct run IDs, identical guest/boot/cluster/node, candidate and derived images where applicable, stable installation, engine and sales, different scenario IDs and complete resets. Verify actual provisioning only on create, infrastructure only on prepare, Initialize and proof only on install. Check refusal of incompatible selection, private output and unchanged sentinel. In finally destroy only the test-owned guest, verify journal/private files and recorded Docker container/image gone. Preserve safe report paths on failure.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_reusable.Lifecycle.test_create_clean -v`
- Related suite: `python3 -m unittest tests.test_reusable tests.test_environment tests.test_local_install tests.test_scenarios tests.test_regressions -v`
- Full safe suite: `python3 -m unittest discover -v`
- Required isolated verification: `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_reusable.GuestLive -v`. A skip cannot establish reuse. Diagnose prerequisites and report any unresolved blocker or residue.

## Optional Developer Checks
None.

## Exit Criteria
- [x] Red test fails for missing command before implementation and passes afterward.
- [x] Focused, related and full offline suite pass without live side effects.
- [x] Each acceptance row has executable evidence, including refusal, interruption, privacy and reset boundaries.
- [x] Gated lifecycle passes across processes with final teardown verified.
- [x] Report skips or optional observations separately from executed evidence.

## Implementation verification

`python3 -m unittest tests.test_reusable.Lifecycle.test_create_clean -v` first exercised the missing guest parser with SystemExit 2 after adapting the test harness to Python 3.8. The same test passed after dispatch was added. Initial discovery found a mock bypass of the extracted Local image check. Verification now runs immediately after each import. The regression test and full discovery passed with 143 executed and 23 opt-in skips. The related suite ran 39 with four opt-in skips. Only the dedicated GuestLive invocation enables live testing.

The required GuestLive command passed in 1213.066 seconds with the supplied candidate. Private reports for guest `reuse-87e7bdac38687523d7f924f0` start at `551b68c809c35c0b31a718a5e493e87e` and end at `417dc86f2e9161b48478ae68f2ab3e6d`. Membership and publication used different applications and completed automatic cleanup. The final explicit reset, inspection and destruction passed, including checks for absent journal, guest container and private image. Offline cases cover injected faults and contention. The live run began during development, before the offline image-check correction and additional reporting and quarantine changes. Its later subprocesses loaded the updated code. No optional developer checks remain.
