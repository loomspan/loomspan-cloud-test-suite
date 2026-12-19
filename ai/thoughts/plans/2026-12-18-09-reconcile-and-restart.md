# Reconcile and restart implementation plan

## Overview
- Ticket: `ai/thoughts/tickets/2026-12-18-09-reconcile-and-restart.md`
- Research: `ai/thoughts/research/2026-12-18-09-reconcile-and-restart.md`
- Outcome: Exercise maintenance against the same confirmed application on an installed, protected local guest.

## Current State
`suite/runner.py::run_cloud` reserves local-install for all four regression checks. `suite/local.py::run_local` creates the guest and owns teardown. InstalledFixture.inspect pins the seed, volumes and engine controller. InstalledFixture.replace deletes only an engine pod. Target.health lacks process identities. Scenarios.application deletes its app on exit. Retry uses a real Reconcile for database faults. QEMU exits on reset and /run, issuer and receiver assumptions currently end at reboot.

## Desired End State
One targeted case or the ordered combined sequence shares a baseline through every selected action. Each transition earns a pass only after recovery and comparison. Existing commands retain their selections, guest isolation, connected gaps and release-credit limits. See the mapping below.

## Scope
### In scope
- Installed checkout, maintenance checks, guest fixture lifetime, tests, report and usage.
### Out of scope
- Other tickets including upgrade, backup and reuse. Preserve untracked tickets 10–12. No connected targets, real host disks, production changes, sibling edits or publication outside the test app.

## Active Project Guardrails
None recorded.

## Impact and Risk Analysis
A reused pod UID can conceal a restarted process. A new boot may legitimately keep pod UIDs. Inspect container IDs, restart counts and kernel boot ID separately. Verify ownership before mutations and fail closed on identity loss. Keep secret comparisons private and persist only allowlisted evidence. Bound readiness waits and never retry an invocation to obtain success.

## Implementation Approach
Use a dedicated `cloud local-maintenance` with private checkout config and required `case` like local-retry. Choose reconcile, settings, backend, engine, reboot or all. This preserves existing CLI selection contracts. Run settings followed by its own reconcile and verify persistence on the final combined reboot. Keep one Scenarios.application context including final reset. Use the existing guard and real packaged installer. Reboot Linux in the same QEMU process because re-entering boot.sh would format the disk.

## Phase 1: Installed workflow and state evidence
### Changes
- [x] `suite/runner.py` CLOUD and run_cloud, `suite/local.py` run_local and new `suite/local_maintenance.py` MaintenanceFixture extending InstalledFixture — validate exact selection before provisioning and again on load, exclude unrelated modes, use authenticated followup and scenario grace. Initialize skipped baseline and selected checks before prerequisites, save running/pass/fail and safe reason per action via case, block successors, retain reset and destruction evidence and nonzero incomplete exit.
- [x] `suite/local_maintenance.py` baseline and compare — retain proof app and a unique scenario app. Verify denial then grant nonowner Manager, compare member/role set and exercise Manager access. Set a private random variable via variables API, check configured names and verify its value through a variable-bound echo config in a dedicated pack using `suite/regressions.py` archive and existing executor. Keep the result private. Confirm once, pin receipt, request, revision and current version. Record a unique successful invocation and privately match historical rows by nonce and stable fields across transitions, including previous checks. Bound pagination and visibility waits. Separate successful result/session evidence from routing. Poll serving before exactly one fresh challenge, check current and new history, never repair.
- [x] `suite/local_install.py` inspect/controller and `suite/local_maintenance.py` snapshot — verify both deployment/ReplicaSet chains, unchanged seed and bootstrap credentials, secret UIDs and private values, storage including database PVC/PV/volume, cluster, issuer, images, guard, connection, runtime IDs and restart counts. Freeze originals separately from allowed changes. Report safe identities and comparison flags only.
- [x] `tests/test_local_maintenance.py` — dispatch, state drift, history, secrecy and blocking.
### Automated verification
- [x] `python3 -m unittest tests.test_local_maintenance tests.test_local_install tests.test_regressions -v` passes offline.
### Optional developer checks
None.

## Phase 2: Maintenance and reboot
### Changes
- [x] `suite/local_maintenance.py` reconcile and settings — reuse `suite/local_retry.py` retry command semantics including both derived images, timeout, no stdin, validated completion and control probes. Run twice with independent comparisons. Read and pin installed cloud.yaml, atomically edit only reloadable manual-upload-bytes for the app via a temporary management pod mounting only config on loomspan-data, no token, cached image, owner 0:10001 mode 0640, finally remove owned writer. Poll /quotas effectiveLimitBytes for a distinct positive value, compare other limits and full expected file privately, repeat after reconcile and later actions. No workload restart allowed.
- [x] `suite/local_install.py` replace and `suite/local_maintenance.py` — share exact running-case, internal created VM/report/server and env.verify checks before mutations. Restrict role to fixed namespace, selector and deployment, recheck owner and UID immediately before UID-preconditioned deletion. Require new ready target pod and container, stable other workload and new engine instance only for engine replacement. Preserve existing recovery behavior.
- [x] `suite/boot.sh`, `suite/virtual.py` VirtualMachine and `suite/local_maintenance.py` reboot — allow QEMU reset, schedule one guest-only systemctl reboot over verified guest transport. Require changed valid /proc/sys/kernel/random/boot_id, same verified VM, node and cluster, new backend and engine containers and fresh connected instance. Accept retained pod UIDs. Bound SSH, K3s, encrypted mounts, ingress, serving and guard checks. No reboot of a supplied target.
- [x] `suite/authenticated.py` issuer and `suite/local_install.py` control/inputs — for maintenance retain initialized issuer tool and state privately on guest disk with restartable pod and same JWKS. Restore volatile trust files and isolated receiver networking/service from existing material, verify trust and guard marker, privileges and live mTLS. Never rerun installation, database setup, promotion, issuer init, publication or variable writes to recover.
- [x] `CLOUD.md` — document selectors, prerequisites, evidence, limitations and cleanup. `tests/test_local_maintenance.py` — transition and GuestLive coverage per testing plan.
### Automated verification
- [x] `python3 -m unittest discover -v` passes offline.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_maintenance.GuestLive -v` proves targeted and combined recovery and destruction.
### Optional developer checks
None.

## Test Strategy
Use deterministic API and VM doubles for negative paths and real disposable guest execution for boot and persistence.

## Acceptance-Criteria Traceability
| Criterion | Code | Tests |
| --- | --- | --- |
| Repeated unchanged | reconcile and snapshot | no-op drift and combined |
| Setting | settings and compare | quota, file and reboot |
| Restarts | replace and reboot | ownership, process and first call |
| Existing data | baseline and compare | state loss matrix |
| Reporting and safety | run_local and case | selection, blocking, cleanup and live reports |

## Risks and Rollback/Recovery
On failure retain sanitized diagnostics and stop dependent actions. Reset only the owned app where safe and destroy only verified run resources via existing finally. Report cleanup failures. Retry with a fresh disposable guest. Revert suite edits independently of retained candidate and siblings.

## References
Ticket and research above, CLOUD.md local installer, ../loomspan-cloud at ad6619c platform/deploy/k3s/README.md and platform/internal/cloudbackend REST handlers.

## Step 4 execution notes

The CLI passes the original private selection into run_local so the second read rejects candidate changes as well as case changes. The maintenance issuer mounts a root-only guest directory under /etc/loomspan. The packaged installer and its seed remain unchanged. The temporary management pod mounts only config and uses a read-only mount except for the settings action. Each transition compares private secret values and identities, database bindings, immutable installation evidence, the staged revision, confirmed receipt and complete cumulative invocation history. Only allowlisted summary evidence is retained.

Both guest cases passed after the disk capacity prerequisite was satisfied. See the testing plan for report IDs, observed identities and cleanup evidence.
