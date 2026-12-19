# Installer failure and retry implementation plan

## Overview
- Ticket: `ai/thoughts/tickets/2026-12-18-08-installer-failure-retry.md`
- Research: `ai/thoughts/research/2026-12-18-08-installer-failure-retry.md`
- Outcome: reproduce one selected fault or repeat per fresh Ticket 07 guest and prove the recovery or refusal with the retained installer.

## Current State
`suite/runner.py::run_cloud` dispatches local-install through `suite/local.py::run_local` with checkout-only inputs, persisted stages, blocked dependencies and VM destruction. `suite/local_install.py::InstalledFixture` promotes after verify-nodes, expects four cumulative control hits through Initialize, and verifies a complete record and named bindings. `suite/cloud.py::terminal` supplies one private prompt. The sibling k3s initialize.go checks prerequisites before bootstrap, then records an ordered prefix. deploy.go can time out after completion. The k3s README directs completed installations to Reconcile after correction.

## Desired End State
Developers can rerun any of nine cases independently. Only a proven fault plus verified recovery or documented refusal earns success. Keep local-install, connected commands, guard enforcement, offline image selection, no release credit and connected gaps unchanged.

## Scope
### In scope
- Suite CLI, disposable guest controls, private observations, case evidence, tests and operating instructions.
### Out of scope
- Sibling edits, live sites, existing clusters, host storage manipulation, publication and general lifecycle testing.

## Active Project Guardrails
None recorded.

## Impact and Risk Analysis
False positives arise from stale logs, wrong timeout, missing checkpoints or a fresh installation replacing durable state. Pin identities and correlate evidence to each invocation. Leave input files private and classify only allowlisted observations. A failed cleanup must remain visible independently of the primary outcome.

## Implementation Approach
Reuse the Ticket 07 lifecycle per case. A shared mutable guest would contaminate preflight and make independent reruns unreliable. Use a real Kubernetes storage quota to constrain allocatable claim capacity without exhausting the host. Intercept the existing private kubectl forwarding boundary for precise interruption without altering Cloud or synthesizing replies.

## Phase 1: Select and observe a guest
### Changes
- [x] `suite/runner.py` CLOUD/run_cloud and `suite/local.py` run_local — add local-retry with one validated case (e.g. case in private checkout config, strip before baseline). Reject invalid selections before provisioning. Select case-specific stages and checks so intentional refusal does not require an authenticated followup. Reuse report persistence, isolation, candidate validation, locking and cleanup.
- [x] `suite/local_install.py` InstalledFixture.initialize and `suite/cloud.py` terminal — share exact argv and private PTY behavior. Keep original defaults. Track receiver deltas per operation, require normal controls on success, bound execution and forbid unexpected prompts. Allow deliberate process-group termination only on verified case trigger, reap child and restore forwarding in finally.
- [x] `suite/local_retry.py` RetryFixture — save separate fault, correction, retry and validation outcomes. Distinguish expected observations, Cloud contract violations, harness failures and blocked/unrun steps. Preserve safe stage/cause/action codes, source (installer, independent observation, suite advice) and diagnostic omissions. Never copy raw subprocess, API, secret, log, key digest or exception content. Fail on leaks or wrong/missing required diagnostics. Save evidence before recovery and retain it on failure.
- [x] `tests/test_local_retry.py` — validate selection, classification, privacy, cleanup and lifecycle.
### Automated verification
- [x] `python3 -m unittest tests.test_local_retry tests.test_local_install -v` — selection and privacy contracts pass with opt-ins unset.
### Optional developer checks
None.

## Phase 2: Inject and recover
### Changes
- [x] `suite/local_retry.py` RetryFixture.actions — reuse preparation through promotion. Verify VM and object UIDs before mutations, restore controls in finally even on assertion/interrupt and verify restoration. Compare normalized before/after inventories including both namespaces, cluster storage and protected input objects. Ignore only expected ephemeral probe churn. Check no premature exposure or unexpected persistence.
- [x] Missing issuer selects an absent issuer then restores the correct selection. Network case forces failed protection verification on Initialize (e.g. withdraw verified eligibility with resource-version pin, require corresponding guard refusal, reverify before promotion). Require exact preflight reason, no prompt, no new service, workload or bootstrap. Never weaken guard. Retry after correction.
- [x] Storage case creates a management requests.storage quota below 1Gi, waits for enforcement and correlates actual PVC admission denial with quota name, request and installer failure via private kubectl stderr. Remove owned quota, retry unchanged and compare prefix.
- [x] Offline and credentials cases separately scale owned DB to zero with no ready endpoints or change only the selected password to a disposable wrong value. Require pending backend after completed bootstrap and fresh controller-linked startup connectivity or login evidence, distinguish TLS and generic waits. Restore replicas/Secret, verify database access and ensure workloads consume corrected credentials (refresh stale owned Pod when necessary). Use packaged reconcile with closed stdin, pinned images and bounded rollout.
- [x] Interrupt after a recorded credential checkpoint and separately after a subsequent owned object is created but before checkpointing it. Gate forwarding at a real API boundary, prove actual signal exit and read back durable incomplete prefix, ownership and unrecorded next object when applicable. Retry identical arguments, files and seed without re-prompt. Require preserved prefix and adoption of that same compatible UID. Conflict case supplies incompatible unowned residue at a known bootstrap resource, checks specific refusal, unchanged UID/content and no takeover. Leave it untouched for VM destruction.
- [x] Repeat after success in authenticated followup. Use `suite/regressions.py` publication/verify and `suite/authenticated.py` Session to confirm a serving version before and after compatible Initialize with same application, receipt/history and authenticated echo. For every successful continuation require InstalledFixture.inspect, guard, credential bytes and identities, complete unique ordered record, full PVC/PV and Longhorn inventory against baseline (account for database and trace projection), and authenticated invocation. Preserve evidence of real contract violations separately from suite errors.
- [x] `tests/test_local_retry.py`, `README.md`, `CLOUD.md` — document and test all cases, precise limitations, report interpretation, cleanup and safe reruns.
### Automated verification
- [x] `python3 -m unittest discover -v` — offline suite green with opt-ins unset.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_retry.GuestLive -v` — each independent guest proves its contract and teardown. Record genuine Cloud failures explicitly.
### Optional developer checks
None.

## Test Strategy
Use deterministic offline evidence mutations and process tests followed by real guest runs per companion plan.

## Acceptance-Criteria Traceability
| Acceptance criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| Specific faults and advice | RetryFixture classification | wrong-cause negatives and live matrix |
| Durable interruption | PTY gate and prefix comparison | two kill points, adoption and echo |
| Correct prerequisites | controls and documented continuation | five independent corrections |
| Repeat and conflict | confirmed session and residue comparisons | repeat and refusal guests |
| Reporting and cleanup | persisted stages and finally | injected exceptions and teardown assertions |

## Risks and Rollback/Recovery
Stop on ambiguous ownership. Preserve sanitized report and use Ticket 07 journal recovery for failed teardown. Rerun on fresh guest only. Removing new dispatch and reverting shared helper changes restores existing behavior.

## References
Ticket and research above, `CLOUD.md#local-installer`, `tests/test_local_install.py::GuestLive`, `../loomspan-cloud/platform/deploy/k3s/{README.md,bootstrap_state.go,bootstrap_storage.go,network_preflight.go}`.

## Implementation observations
Use `case` in the checkout-only configuration. The two interruptions hold a real successful kubectl response in a private forwarding process until the supervisor kills the process group. The helper forwards all other calls unchanged. The guest-owned quota is 512 MiB against the 1 GiB history request. The invalid-password correction refreshes only the controller-linked backend Pod by UID.

Cloud's rollout.go resets both pending names at the start of each poll and deploy.go submits engine before backend. The deadline may therefore list the engine first and then the backend, or just the backend. Accept only those exact messages, require independent engine readiness, a pending controller-linked backend, fresh cause-specific logs and the corresponding database control. Keep raw output private on mismatches.
