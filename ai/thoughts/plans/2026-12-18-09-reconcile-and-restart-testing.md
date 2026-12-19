# Reconcile and restart testing plan

## Change Summary
Verify a maintenance sequence against a single confirmed application on a fresh installed guest. Exercise individual selections and all actions together.

## Impacted Areas and Risks
| Area | Risk | Evidence |
| --- | --- | --- |
| Installer and settings | Hidden rollout or ineffective edit | Per-action process and quota comparisons |
| Persistence | New data masks loss | Immutable baseline plus cumulative history |
| Pod and VM ownership | Wrong deletion or simulated restart | Rejection before mutation, UID preconditions and boot evidence |
| Reports | False pass or leaked material | Fault injection, sentinel scan, actual cleanup |

## Existing Coverage and Environment Constraints
Use unittest, temporary private configs, mocks and subTest as in tests/test_local_install.py, tests/test_local_retry.py and tests/test_regressions.py. Existing engine replacement and connected reconcile checks lack boot coverage. Offline tests must never provision. Live GuestLive uses the existing lock and sentinel KUBECONFIG, disposable WSL2 Linux Docker with /dev/kvm, six CPUs, 9 GiB available memory, 36 GiB free, verified cached dependencies, JDK 21, pinned framework inputs, Go and retained checkout per CLOUD.md. Keep siblings read-only and use only temporary virtual disks, no connected services or host reboot.

## Failing Test First
- Name: Maintenance.test_selection
- Type: offline CLI contract
- Location: `tests/test_local_maintenance.py`
- Arrange/Act/Assert: Write mode 0600 checkout config with case all. Patch run_local, call main with cloud local-maintenance --config and assert successful dispatch into installed authenticated maintenance.
- Expected pre-fix failure: parser rejects unknown cloud command before dispatch.

## Tests to Add or Update
All tests below live in `tests/test_local_maintenance.py`. Use synthetic identifiers and secrets and verify failures through saved reports.

### 1. Maintenance.test_selection and test_blocking
Offline runner with mocked VM and stages. Cover all six case choices, invalid, missing, extra, external or changed config, incompatible modes and rejection before provisioning. Assert network isolation check exists for InstalledFixture.actions, selection order, skipped successors on setup or transition failure, interrupt handling, reset and teardown even on failure, nonzero cleanup errors. Scan saved evidence for injected exception, installer output, credentials, variable, caller, arguments, session and result sentinels.

### 2. Maintenance.test_preservation
Scripted session with confirmed receipt and paginated historical records. Require one seed, grant and publish only, real permission checks, variable-dependent expected response and fresh challenge per transition. Mutate each identity, role, permission, configured flag, current version, receipt, old and new row, history cursor, session and result independently. A wrong first call must fail even when a second would succeed. Never invoke on serving timeout. Check bounded polling for transient visibility.

### 3. Maintenance.test_reconcile_settings
Fake installer, guest and quota responses. Require two independent successful unchanged runs, edit, reload and subsequent reconcile with same image arguments and probe evidence. Inspect writer mount, owner, permissions, atomic rename and cleanup on failure. Reject bad completion, timeout, no effective change, unrelated limit/file changes, post-reboot reversion, secret or volume drift, new pod or same-pod container restart. Allow changing usage.

### 4. Maintenance.test_replacement and test_reboot
Offline verified-VM doubles and synthetic owner chains. Reject external, uncreated, substituted, wrong report, stale node, mismatched controller, terminating and wrong-case targets before deletion or reboot. Check fixed namespace and exact deletion UID. Reject stale replacement, unrelated restart, unchanged or malformed boot ID, K3s-only restart, changed cluster, stale process or connection, missing guard, wrong JWKS and readiness timeout. Accept retained pod UIDs on genuinely changed boot with fresh processes. Assert fixture restoration preserves issuer and never reruns setup.

### 5. GuestLive.test_maintenance
Opt-in integration following tests/test_local_install.py GuestLive. Run targeted reconcile and combined all in separate fresh guests. Check real packaged install and protection, independent before/after evidence on each transition, effective setting through reboot, historical continuity, first invocation success, no skipped selected checks, reset, untouched sentinel, sanitized report, no release credit and destroyed owned VM with state removed. Never weaken a failing check to accommodate observed Cloud behavior.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_local_maintenance.Maintenance.test_selection -v`
- Related: `python3 -m unittest tests.test_local_maintenance tests.test_local_install tests.test_local_retry tests.test_regressions -v`
- Full offline with live flags unset: `python3 -m unittest discover -v`
- Required isolated integration: `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_maintenance.GuestLive -v`

## Optional Developer Checks
None.

## Exit Criteria
- [x] CLI red test fails for missing selection support before implementation.
- [x] Focused, related and full offline suites pass without live effects.
- [x] Live targeted and combined runs pass with all five ticket criteria evidenced and cleanup confirmed.
- [x] Drift, recovery, ownership, redaction and failure propagation tests pass.
- [x] Report any blocked live proof explicitly. No manual substitute.

## Step 4 verification

The focused CLI test initially raised SystemExit 2 for the unknown local-maintenance command. It passed after dispatch was implemented. The offline tests caught a missing stdin forwarding parameter in InstalledFixture.kube before the guest reached the configuration writer. The wrapper now forwards keyword arguments to Local.kube. The ownership, drift, failure and redaction tests passed.

The first combined run (0413ad06fba3cdf1302cf3f22527c591) was interrupted during storage setup to correct that wrapper and reported destroyed. Subsequent runs (1eca4158d2702c4c6192421c1f664b09, 326d3367d104b9e4f3eaa24025b000d8 and e2949923579db81f0c90228f7c01656f) reported guest-disk at cluster preflight, nothing-created and skipped dependents. Windows C had under 36 GiB free. These attempts provided no maintenance proof.

Related offline verification ran 47 tests with 12 opt-in skips. Full discovery ran 136 tests with 20 opt-in skips. Both passed after correcting the reboot timeout mock and adding configuration identity and temporary pod cleanup checks.

After additional host space became available, the unchanged preflight passed. Combined guest 577cc65a94fe3aebf297c59945a75a07 passed every stage. All three Reconciles recorded two control HEADs each and left both workloads and the connected engine instance unchanged. The application quota changed from 100000000 to 12345678 bytes and stayed there through the third Reconcile, both Pod replacements and reboot. Each replacement changed only the intended Pod and container, with a fresh engine instance for engine replacement. The kernel boot ID, both containers and engine instance changed on reboot. The engine retained its Pod UID and the backend acquired a new one. The report matched one application, revision, request and version with history growing from one to eight successful challenges. Reset completed, the guest was destroyed and its journal was absent.

Fresh targeted guest 6f8c89024e8374f9e932050f4757c6fd passed both unchanged Reconciles. Each recorded two HEADs and unchanged process and settings identities. History grew from one to three successful challenges. Reset completed, the guest was destroyed and its journal was absent. Both reports had no gaps. The combined and targeted GuestLive command exited zero in 3648.7 seconds.
