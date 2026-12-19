# Local backup and replacement recovery testing plan

## Change Summary

Verify the new local-recovery CLI against the [implementation plan](2026-12-18-11-backup-and-recovery.md), [ticket](../tickets/2026-12-18-11-backup-and-recovery.md) and [research](../research/2026-12-18-11-backup-and-recovery.md). Cover strict selection, source capture, protected transfer, independent recovery, first invocation and cleanup. No additional design guardrails recorded.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Lifecycle | Source writes overlap backup or replacement | Ordered calls and destroyed source journal |
| Data | Valid unrelated history, missing sidecars or wrong key | Component mutations and exact history |
| Protection | Unverified node, stale handles or weakened Initialize checks | Identity drift, binding and guard rejection |
| Privacy | Leaked secrets or unrelated deletion | Sentinel files and report scans |
| Application | Population repeated on replacement | Operation trace and first-response assertions |

## Existing Coverage and Environment Constraints

Python unittest and unittest.mock run offline. tests/test_cloud.py covers site descriptors. tests/test_local_install.py covers Initialize. tests/test_local_maintenance.py exercises Persistence and the opt-in GuestLive pattern. None performs a local replacement restore. Run from Ubuntu WSL with the suite lock, sibling Cloud Go sources, verified retained checkout candidate, pinned images and package dependencies, Docker and /dev/kvm. Check suite.virtual.capacity before each guest and allow space for the private target copy. One VM at a time. No external site, existing cluster, host mounts or release credentials.

## Failing Test First
- Name `test_local_recovery_selection`
- Type offline CLI regression in `tests/test_local_recovery.py`
- Arrange a private checkout config and patch provisioning. Assert local-recovery is in runner.CLOUD then dispatch through main and verify local handling only. Reject external paths, missing/extra fields, malformed candidate, unsafe file permissions or unexpected selection before provisioning.
- Expected initial failure is the absent local-recovery command in CLOUD.

## Tests to Add or Update

All new cases belong in `tests/test_local_recovery.py`. Use temporary suite roots, fake identities, synthetic credentials and captured command calls for offline tests. Keep existing tests for ordinary scenario cleanup and installer identity strictness.

### 1. `test_ordered_recovery`
- Offline coordinator with mocked VM lifecycle and stage boundaries. Assert distinct scopes and directories, same verified candidate, one source population, closed transport, destruction then replacement, fresh node and cluster IDs, verify-nodes then promotion before Recover, terminal report and no release credit.
- Inject repeated IDs, foreign VM, changed candidate, stage exceptions, KeyboardInterrupt and failed source destruction. Assert no dependent stage, failed status, explicit blocker and cleanup for each created leg.

### 2. `test_quiescent_capture`
- Offline guest command test with representative CronJob, Job, Pod, PVC, PV, snapshot and backup responses. Assert suspend, drain, writer shutdown and exit before pg_dump and both full encrypted captures. Check true backup source links, SQLite sidecars and rechecked silence.
- Reject stuck Jobs, resumed schedules, unexpected writers, missing key, handle changes, partial or failed backups, same snapshot role substitution, timeouts and interrupted transfer.

### 3. `test_backup_gate`
- Offline integrity test with two independent synthetic sets and real temporary files. Drop each component, swap otherwise valid history, mutate dump, target block, role, volume ID, candidate or passphrase. Assert specific safe component failure and zero Recover calls. Verify unchanged originals still pass. Reject traversal, symlinks, duplicate paths and oversized streams where applicable.
- Test private ownership and permissions, unrelated backup sentinel, replaced directory identity and cleanup errors. Search persisted reports, captured stdout/stderr and command arguments for marker passwords, key bytes, archive content, variable values, token and history payload, including on exceptions.

### 4. `test_replacement_gates`
- Offline installer and storage fixtures with exact Recovery inputs, decimal bytes and canonical PV quantities. Check pg_restore fails on errors, both backup URLs resolve to intended volumes, readiness and detachment precede terminal recover using both flags, no seed or empty history. Reject wrong mode, incomplete restore, attached or reused volume, stale UID, wrong size, missing sidecar, promotion drift and changed key. Assert no serving attempt after any prerequisite failure.
- Mutate recovered binding, policy, variable, Console or TLS continuity and verify failure. Ensure recovery input forms cannot satisfy normal Initialize checks.

### 5. `test_recovered_application`
- Offline scoped transport using Ticket 09 response patterns. Verify original IDs and receipt, manager access, variables, quotas, history and revision before the first fresh echo. Reject drift, missing rows, session reuse, incorrect response and extra rows. Assert no create, stage, publish or source request after handoff.

### 6. `GuestLive.test_recovery`
- Opt in with both environment variables below. Use locked(), a private config, a real Report and sentinel KUBECONFIG as in tests/test_local_maintenance.py. Run run_cloud once. Require source capture, actual negative component rejections before serving, successful replacement guard evidence, distinct identities, matched set and recovered bindings. Require renewed credentials, unchanged application and publication evidence, history count one then two, expected first invocation and successful health.
- Assert both VM journals removed, explicit transfer cleanup, untouched sentinel, no sensitive fields or release credit and exit zero. Print only report path and safe failure codes. Never run this test by default.

## Safe Verification Commands
- Focused red then green `python3 -m unittest tests.test_local_recovery -v`
- Related suite `python3 -m unittest tests.test_local_install tests.test_local_maintenance tests.test_scenarios tests.test_environment tests.test_cloud tests.test_runner tests.test_report -v`
- Full offline suite `python3 -m unittest discover -v` with live flags unset.
- Configured end-to-end gate `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_recovery.GuestLive -v`. A skipped test leaves actual recovery unverified.

## Optional Developer Checks
- None.

## Exit Criteria
- [x] Initial selection test fails for the intended missing capability.
- [x] Focused, related and offline discovery pass without live operations.
- [x] Configured end-to-end run passes and documents actual component, guard and application evidence.
- [x] Inconsistent sets fail before serving. Injected failures preserve ownership, privacy and cleanup status.
- [x] All four acceptance criteria have executable evidence. Report any unrun gate explicitly.

## Verification observations

The initial focused command failed at test_local_recovery_selection because local-recovery was absent from runner.CLOUD. Subsequent offline selection and ordinary scenario checks passed. Backup transfer uses memory, so traversal, link and duplicate path injection targets the Longhorn archive. Filesystem replacement tests target the private per-leg working directories.

The third run stopped on the suite's Initialize-specific completion check. The Recover command in Cloud platform/deploy/k3s/cli.go emits a different three-line receipt. The suite now requires that exact recovery receipt and rejects the Initialize message.

Configured live verification passed in private report c70b0064aee8e463e9c23566b30a7aa9 using candidate 97b317593bfb96d9cce3ac693f3adca8. Source and replacement had distinct cluster and node IDs. Both passed guard checks. The source captured both encrypted volumes and PostgreSQL, and all five input rejections passed. Recovery verified the original set and detached restored volumes before serving. The original publication, grants, variable and history matched, and the first new invocation increased history from one to two. Both VM journals and work directories were removed. Transfer was released. No release credit. Offline discovery passed with 155 tests including 22 opt-in skips.
