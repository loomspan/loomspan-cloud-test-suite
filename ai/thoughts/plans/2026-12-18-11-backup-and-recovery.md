# Local backup and replacement recovery implementation plan

## Overview
- Ticket `ai/thoughts/tickets/2026-12-18-11-backup-and-recovery.md`
- Research `ai/thoughts/research/2026-12-18-11-backup-and-recovery.md`
- Demonstrate a confirmed publication and durable application data survive loss of the source cluster using real backup bytes and the packaged Recover command.

## Current State

`suite/local.py` run_local owns one VM, one work directory and one report finish. InstalledFixture.actions in `suite/local_install.py` creates credentials and a config seed for Initialize. Fixture.followup checks health after the consumer and Scenarios.application resets its app on exit. Persistence.verify in `suite/local_maintenance.py` already compares history before invoking. The designated `suite/rehearsal.py` checks descriptors from a site. Cloud's recoverCluster in `../loomspan-cloud/platform/deploy/k3s/recover.go` begins with a restored database and detached encrypted handles. It cannot establish that a valid history volume belongs to that database.

## Desired End State

One local-recovery command proves capture provenance, independent protection and restoration, rejects inconsistent inputs before serving, verifies continuity against the source baseline and reports both ownership lifecycles plus private transfer cleanup.

## Scope
### In scope
- One checkout candidate, sequential isolated KVM installations, PostgreSQL and Longhorn backup transport, negative checks, application proof, report and instructions.
### Out of scope
- Changes to siblings, site recovery, production, external resources, host block devices, publication of artifacts, release credit, upgrades, reusable backup imports and empty history.

## Active Project Guardrails

None recorded.

## Impact and Risk Analysis

Only one guest fits. A shared VM, reattached source disks or a second namespace would leave possible source dependencies. Filesystem copies alone bypass Longhorn recovery. Avoid host mounts or network services. Keep archives in a private per-run location, bound transfer size/time and keep secrets out of arguments, persisted evidence and errors. A source cleanup failure blocks replacement. Preserve the retained candidate and all unrelated files. Capture both filesystems under one uninterrupted writer exclusion interval. Neither completed backups alone nor successful installer validation proves a common point.

## Implementation Approach

Build a dedicated two-leg coordinator around VirtualMachine, Local and InstalledFixture, reusing stage logic and the suite lock. Use a guest-local Longhorn backup target (private NFS export backed by the disposable guest disk, restricted to the guest, never a host export). Move its complete contents off cluster over the existing private exec channel and rehydrate the target in guest two. Validate the pinned version's actual CRDs and completion semantics live. Keep the original trusted component inventory in coordinator memory separate from transferred data. Never depend on source connectivity after capture.

## Phase 1: Own the run and preserve the baseline

### Changes
- [x] `suite/runner.py` add local-recovery to CLOUD and run_cloud. In `suite/local_recovery.py` implement run_recovery with strict private source=checkout and candidate ID only. Reuse local.baseline, amd64 and offline archive checks, cached prerequisites, capacity and VM verification. Allocate distinct journal names, work directories and report groups with scope local-recovery, releaseCredit=false and local connected gaps. Save running, pass, unmet, failure and blocked stages, bounded fixed reasons and cleanup on every exit including interruption. Finish once. Verify owned VM type, scope, IDs and guest identity before disruptive operations.
- [x] `suite/local_recovery.py` run installed source actions through isolation with scenario grace and network checks. Use a recovery-specific scoped Scenarios session and _Application for source population with disposal by VM destruction explicitly recorded. Close transport before shutdown. Keep original control/application IDs, safe step fields and Persistence baseline in memory after one successful verify. Do not call the ordinary followup teardown against a stopped source. Leave ordinary scenario reset semantics intact.
- [x] `tests/test_local_recovery.py` exercise selection, ownership, interruption and blocked replacement.

### Automated verification
- [x] `python3 -m unittest tests.test_local_recovery tests.test_scenarios -v` proves selection, cleanup and unchanged scenario lifecycle.

### Optional developer checks
- None.

## Phase 2: Capture and validate one backup set

### Changes
- [x] `suite/Dockerfile.guest` provide guest-only NFS server support from the existing Debian build if needed. In `suite/local_backup.py` establish an empty dedicated target, wait for Longhorn availability. Resolve actual PVC, PV, encrypted handle, UID, access and size for shared and history. Suspend loomspan-retention, verify suspension, drain active Jobs and Pods before scaling backend and engine to zero. Wait for actual exit, reject other writers, recheck throughout and after capture. Use restricted read-only keepalive mounts if needed for snapshots. Inventory whole history including SQLite sidecars and verify protected shared key presence without printing contents.
- [x] `suite/local_backup.py` use postgres Pod pg_dump custom format of postgres with ownership and grants. Create Longhorn snapshots and backups for both encrypted volumes via pinned storage APIs. Require exact volume/snapshot association, completed nonempty distinct backups and expected target URLs. Export all target metadata and blocks with integrity checks. Store dump and target separately from original passphrase. Bind observed bytes, component roles, backup IDs, source cluster/node/installation, candidate and random set ID in a trusted in-memory manifest. Compare key and credential continuity privately. Expose only safe IDs, counts, component outcomes and non-secret provenance digests. Never serialize keys or their verification tokens.
- [x] `suite/local_recovery.py` own exclusive private staging (0700 directories, 0600 files or memory), bounded transfer and safe regular-file paths only. Reject missing, mixed, truncated, substituted and wrong-credential inputs against the original inventory before restore. Exercise these rejections on real set derivatives using the same gate, with specific expected reasons and no serving workloads. Never mutate originals. Destroy source successfully before replacement starts. Restrict cleanup to owned resources, refuse identity changes and record failed cleanup.
- [x] `tests/test_local_recovery.py` cover quiescence ordering, failed backups, unsafe paths, mismatches and private cleanup.

### Automated verification
- [x] `python3 -m unittest tests.test_local_recovery tests.test_environment -v` proves capture gates and scoped cleanup.

### Optional developer checks
- None.

## Phase 3: Restore and prove continuity

### Changes
- [x] `suite/local_recovery.py` verify distinct cluster and node UIDs despite reused node name. Run fresh prerequisites through promotion including independent guard and network controls. Split operator Secret preparation from seed generation in `suite/local_install.py` InstalledFixture.inputs. Use fresh DB credentials and TLS, original protected passphrase only. Never Initialize, seed, run proof creation or republish on replacement.
- [x] `suite/local_backup.py` import verified dump using pg_restore with exit-on-error into fresh encrypted PostgreSQL with existing roles. Rehydrate target before synchronization, resolve exact two backups and restore new encrypted nonmigratable rwx/rwo Longhorn volumes from those URLs. Require observed completed restore, matching provenance and capacity, distinct UIDs and detached unused state before binding. Verify history inventory against capture before serving using a temporary read-only mount if needed, removing temporary bindings safely and waiting for detachment. Recheck promotion, identity and inputs before Recover.
- [x] `suite/local_recovery.py` invoke Local.command recover via cloud.terminal with both recovered flags, explicit images, fresh ingress, issuer and postgres CA settings. Check completion, control probes and installer-created scheduling readiness. In `suite/local_install.py` factor expected bootstrap inputs and binding checks for strict recovery overrides (empty ConfigDigest, decimal byte capacities, Recovery.Shared and History Handle/UID/Capacity, EmptyHistory false, matching PV CSI and canonical quantities). Preserve Initialize checks. Require unchanged variable key and renewed Console and TLS credentials. Verify installed health, guard marker, isolation, migrations, connection and scheduling after readiness.
- [x] `suite/local_recovery.py` reconnect original control and application IDs through a fresh ingress Session and scoped Scenarios. Rebind Persistence.app only, verify original receipt, grants, variables, quotas, revision, exact history and first fresh result with one new history entry. Check health and record disposal outcomes.
- [x] `tests/test_local_recovery.py` add replacement and opt-in GuestLive checks. Document prerequisites, config, commands, protection, failure handling, cleanup and limits in `CLOUD.md` and link from `README.md`.

### Automated verification
- [x] `python3 -m unittest discover -v` passes offline.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_recovery.GuestLive -v` proves sequential real backup, negative gates, Recover, continuity and cleanup.

### Optional developer checks
- None.

## Test Strategy

Use deterministic offline state and command doubles for faults and the configured sequential KVM run for actual storage and application evidence. See the companion testing plan.

## Acceptance-Criteria Traceability
| Acceptance criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| Consistent set and independent guard | Capture manifest, identity, promotion and restore gates | Ordering faults and live UIDs and bindings |
| Application continuity | Persistence.verify after fresh session | Drift cases and live first invocation |
| Unsafe inputs blocked | Trusted component validation and installer | Negative derivatives and no deployment assertions |
| Ownership and privacy | Two journals, private transfer and report | Interruption, sentinel checks and live cleanup |

## Risks and Rollback/Recovery

Fail closed on unavailable backup APIs, ambiguous completion, stale guard or cleanup. Destroy only verified owned VMs through Environment.destroy. Report pending journal names and protected leftovers for scoped cleanup after interruption. Retry from a fresh run. Never relax protection or switch to simulated evidence to clear a live failure.

## References
- Ticket and research above, `suite/virtual.py`, `suite/environment.py`, `suite/report.py`, `suite/scenarios.py`, `../loomspan-cloud/platform/deploy/k3s/README.md` and `../loomspan-cloud/docs/runbook-k3s.md`.

## Implementation observations

Transfer uses bounded in-memory byte strings (128 MiB dump and 256 MiB target) instead of host backup files. The trusted manifest and original credentials remain in coordinator memory. Only the installer gets a private passphrase file in each identity-checked work directory. A restricted BusyBox reader uses separate read-only mounts as the owner of each protected file. The replacement mounts temporary Retain bindings, checks the protected variable key and every history.sqlite file digest, then removes those objects with UID preconditions and waits for detachment before Recover. Both guests use separate TLS roots and derive independent guest-only image layers from the same reverified checkout.

The first diagnostic run established that NFS clients are the Longhorn manager and instance manager Pods. Export only to their two verified guest-local addresses. Its target-export failure blocked replacement and cleanup destroyed the source and removed the work directory. Freeze the private export after both Completed records. A second diagnostic run isolated a failure packing the target in the guest. Verify the regular-file inventory and individual SHA-256 digests in the guest and coordinator, construct the archive in memory, and verify every imported file again before synchronization. A live run (77742ec8a3a6d2d9e6b98ee6d7bcac84) captured 89 files and one SQLite file, rejected all five negative inputs, and destroyed the source before replacement.

The third run stopped on the suite's Initialize-specific completion check. The Recover command in Cloud platform/deploy/k3s/cli.go emits a different three-line receipt. The suite now requires that exact recovery receipt and rejects the Initialize message.

Configured live verification passed in private report c70b0064aee8e463e9c23566b30a7aa9 using candidate 97b317593bfb96d9cce3ac693f3adca8. Source and replacement had distinct cluster and node IDs. Both passed guard checks. The source captured both encrypted volumes and PostgreSQL, and all five input rejections passed. Recovery verified the original set and detached restored volumes before serving. The original publication, grants, variable and history matched, and the first new invocation increased history from one to two. Both VM journals and work directories were removed. Transfer was released. No release credit. Offline discovery passed with 155 tests including 22 opt-in skips.
