# Reusable local Cloud environments Implementation Plan

## Overview
- Ticket: `ai/thoughts/tickets/2026-12-18-12-reusable-environments.md`
- Research: `ai/thoughts/research/2026-12-18-12-reusable-environments.md`
- Outcome: Retain one isolated, verified KVM guest across explicit CLI calls, with independent application checks and ownership-checked teardown.

## Current State
On main at 36e1fa5 only Step 1 research was untracked. `suite/__main__.py:main` holds the suite lock but named commands assume Docker fixtures. `suite/local.py:run_local` requires every installed regression, temporary work and final destruction. `suite/virtual.py:VirtualMachine.provision` saves healthy at K3s readiness. `suite/local_install.py:InstalledFixture.actions` continues through infrastructure, installation, sales proof, network and followup. `suite/scenarios.py:Scenarios.application` verifies new ownership and resets in finally but loses its block on process death.

## Desired End State
Use a separate `python3 -m suite guest ACTION NAME` command. Require private `--config FILE` for create (absent → clean K3s), prepare (clean → prepared through Check), install (prepared → installed through proof and health), run (installed → installed, explicit membership or publication or applications group), and reset (installed, verified scoped cleanup). Inspect and destroy need only NAME. Action implies exact required start. Reject mismatches without implicit promotion, fallback, or replacement. Existing local-install remains the disposable full proof.

## Scope
### In scope
- Local checkout candidate, suite-owned single VM, private checkpoint, lifecycle evidence, scoped reset and documented recovery.
### Out of scope
- External targets, guest restarts, snapshots, shared disruptive/network qualification, release credit, sibling edits, publishing and automatic garbage collection.

## Active Project Guardrails
None recorded. Preserve existing administrator guard, eligibility and disposable-only checks.

## Impact and Risk Analysis
A released flock cannot prove the prior process finished. A matching name cannot establish ownership. The outer container boot formats storage. Never restart it. Temporary proxy, derived image metadata, profile and storage passphrase need explicit handling. Replaying proof or promotion violates new-object assumptions. Reports and old results must never authorize deletion or substitute for live checks.

## Implementation Approach
Use a small dedicated orchestrator and the existing ordered fixture actions. This avoids relaxing completeness or cleanup for any existing runner. Retain only necessary private data in the atomic private journal or a scope-bound private location. Recreate temporary proxy and validated release each invocation. Checkpoint after Check keeps infrastructure and generated inputs together while preserving real verify-nodes, promotion and Initialize as fresh installation evidence.

## Phase 1: Lifecycle and lease
### Changes
- [x] `suite/__main__.py` main and new `suite/reusable.py` — parse exact action options with masked errors, validate again at dispatch and hold existing nonblocking lock from journal load through report and final write. Keep generic fixture commands from operating on reserved guests, including destroy. No path for arbitrary servers, command execution or app IDs.
- [x] `suite/environment.py` Environment.begin and `suite/virtual.py` VirtualMachine.provision — persist version, name, guest kind and initial incomplete intent before creation, with no reusable healthy window. Keep existing callers unchanged. Bind scope, expected single resource shape/name, server ID, image and external=False. Validate private files and refuse unsafe paths. Record run/action and busy before mutations. Publish ready only on complete verification and successful reporting. On failure quarantine, leaving interrupted busy unavailable. Inspect projects validated safe fields, last run, checkpoint, uncertainty and recovery even when stopped. Never clear a lease through inspection.
- [x] `suite/reusable.py` — guard destroy independently of build availability. Require own matching journal and resource ownership, reject replacements, use Environment.destroy checks and cleanup-pending retry including already missing resources. Allow only provable partial cleanup. Remove associated private state on teardown. Never sweep by prefix.
- [x] `tests/test_reusable.py` — selection, lock, transitions, interruption, ownership and teardown tests.
### Automated verification
- [x] `python3 -m unittest tests.test_reusable tests.test_environment -v` — lease contention and wrong targets cause zero side effects.
### Optional developer checks
None.

## Phase 2: Verified checkpoints
### Changes
- [x] `suite/reusable.py` — match run_local private checkout validation, baseline candidate/receipt/archive and amd64 requirements. Pin build evidence including Cloud, Framework and image identities. Check capacity and cached dependencies on creation as appropriate, avoid charging provisioning headroom again for running guests. Verify VM, boot ID, K3s and node each time. Require absent Cloud resources and no premature promotion on earlier states. Compare checkpoint identities before advancing.
- [x] `suite/local_install.py`, `suite/local_images.py`, `suite/reusable.py` — consume InstalledFixture.actions by stage, preserving 5s fixture grace and Check status. Save prepared namespace/runtime and dependency identities, readiness, issuer fingerprint, revision, profile, derived images/OCI and private passphrase. Reconstruct Local in a new temporary directory, copy validated derived metadata onto the validated base release and recreate private inputs. Match guest network/guard and live workload images, issuer, DB/storage, expected controls and prerequisite Check before install. Preserve original control request counts and promotion preconditions. Do not rerun Prepare or import workloads on resume.
- [x] `suite/reusable.py` — execute verify-nodes through proof once. Pin installed identity, engine instance and sales application. On resume compare InstalledFixture.installed/inspect, ingress, health and live owner status against saved values before mutation. Never adopt changed values. Mark observed drift unavailable. A wrong config or start state alone must not overwrite the checkpoint.
- [x] `tests/test_reusable.py` — prove stage execution counts and drift rejection.
### Automated verification
- [x] `python3 -m unittest tests.test_reusable tests.test_local_install -v` — real fixture contracts remain intact and no installation stages replay.
### Optional developer checks
None.

## Phase 3: Independent checks, recovery and evidence
### Changes
- [x] `suite/scenarios.py`, `suite/reusable.py` — reuse Fixture.followup and regressions with fresh checks per invocation. Persist create intent before POST and confirmed new owner/slug ID before later operations through an optional lifecycle hook. Keep automatic reset. Clear pending only after confirmed absence and control survival. Explicit reset verifies health and control, reports no work when clean, and can resolve confirmed outstanding scenario state after revalidation of ownership and installation. Handle already deleting/absent safely. Never delete on ambiguous create or ID mismatch, or clear unrelated quarantine. For uncertain interruptions require verified destroy and recreate.
- [x] `suite/reusable.py` — use Report and fixed safe reasons. Record per-run build, guest/cluster, checkpoint and installation identifiers, executed/reused/skipped/reset dispositions, recovery guidance, releaseCredit=false and intentional retention distinct from failed cleanup. Fail missing required stages, checks, failed or unresolved reset. Never serialize raw journal, credentials, request bodies, tokens or private snapshots.
- [x] `CLOUD.md`, `README.md` — show complete sequence, exact prerequisites, disposable alternatives, running CPU/memory/disk costs, sensitive files and Docker access, interruption/reset limits and verified cleanup.
- [x] `tests/test_reusable.py` — scenario, privacy and gated subprocess GuestLive lifecycle with guaranteed final teardown.
### Automated verification
- [x] `python3 -m unittest discover -v` — offline suite passes.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_reusable.GuestLive -v` — prove actual cross-process reuse and teardown.
### Optional developer checks
None.

## Test Strategy
Use temporary homes and deterministic fakes for refusal and interruption, then separate CLI processes on one newly owned KVM guest. See companion testing plan.

## Acceptance-Criteria Traceability
| Acceptance criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| Provision, prepare, install, reuse | checkpoint transitions and ordered stages | subprocess identity and execution counts |
| Reset and invalidation | scenario journal, lease and health gates | unrelated app, drift, contention and failure tests |
| Isolation and recovery | allowlist, quarantine and verified destroy | interrupted and replacement tests |
| Docs and private reports | CLOUD guide and projected evidence | canary and disposition assertions |

## Risks and Rollback/Recovery
Keep failed journals available for inspection. Resolve only independently verified scoped cleanup, otherwise destroy by verified ownership and recreate. If identity cannot be established leave resources untouched for investigation. Destroy retained guests before reverting support. Existing disposable commands remain available.

## References
Ticket and research above, `suite/candidate.py`, `suite/authenticated.py`, `suite/report.py`, `tests/test_scenarios.py`, `tests/test_local_install.py`.

## Implementation notes

The guest journal stores the checkpoint and passphrase together under the existing private suite root. The dispatch function takes the lock itself so direct calls have the same protection as the CLI. The retained VM subclass supplies initial metadata to Environment.begin. Local.verify_image shares the existing import checks with resume. InstalledFixture.actions already exposes the required boundaries, so its disposable callers and the image derivation algorithm remain unchanged.

Recovery requires a confirmed new application, a matching installation, owner and generated slug, and a healthy sales control. A failed case combined with failed cleanup stays quarantined. The API transport must return Cloud's specific missing-application response before absence counts. Inspection is a journal projection, with live verification on use. No report authorizes cleanup.
