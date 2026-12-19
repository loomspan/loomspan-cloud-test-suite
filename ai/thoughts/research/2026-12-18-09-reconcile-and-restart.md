---
date: 2026-12-19
repository: loomspan-cloud-test-suite
branch: main
commit: 248f254993a4cfb16d965474a8e47833565a14e1
ticket: ai/thoughts/tickets/2026-12-18-09-reconcile-and-restart.md
tags: [k3s, reconcile, restart, persistence]
---

# Cloud reconciliation and guest restart research

## Research Question

What does the installed guest preserve today, how are supported settings and existing application data observable, and where do the current checks stop?

## Summary

The guest already runs a packaged installer and protected workloads on encrypted storage. Existing tests cover an engine deletion and installer retries. The VM currently exits on reboot. The issuer and in-guest trust files have shorter lifetimes than the stored application data. Cloud exposes effective quota settings, membership, configured variable names, publication receipts and invocation history separately.

## Repository State

At 2026-12-19T01:41:00-08:00 main was eight commits ahead of origin/main. Only the supplied tickets 09–12 were untracked. Tickets 10–12 are separate work. The supplied retained candidate 97b317593bfb96d9cce3ac693f3adca8 corresponds to Cloud ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691. Sibling ../loomspan-cloud HEAD is fc17d8a. Cloud documentation references below use the candidate revision. The cited cloudbackend files under platform/internal are unchanged between these commits. This investigation used source inspection only.

## Current Behavior and Data Flow

- `suite/runner.py:134-156` dispatches Cloud commands. `suite/local.py:554-595,680-724` creates a report-scoped VM, initializes skipped steps, runs ordered fixture actions until failure and attempts destruction in finally. `suite/authenticated.py:303-331,355-373` saves case outcomes and closes the same-run guest session after scenario cleanup. A consumer exception becomes consumer-failed.
- `suite/local_install.py:19-38,95-127,145-176` sequences control setup, derived workloads, guard preparation, encrypted PostgreSQL, promotion and packaged initialization. `suite/local.py:289-350` creates database credentials and roles and mounts the db PVC in encrypted mode. Those provisioning commands create state. `suite/local_images.py:81-85` consumes issuer and control roots. `CLOUD.md:158-193` distinguishes derived guest workloads from release qualification.
- `suite/cloud.py:566-571` compares health around a single connected reconcile. `suite/local_retry.py:455-472,483-505` uses closed stdin, both derived image overrides, a bounded subprocess, completion text and two additional control HEAD requests for database recovery. Its repeat scenario reruns Initialize. The saved snapshot and request check cover different evidence from invocation history.
- `suite/local_install.py:209-304,333-379` validates the immutable bootstrap record against the initial seed digest, credentials, binding UIDs, deployment generation, engine ReplicaSet, guard marker and privileges. Health compares identity, connected instance and JWKS. Replacement requires the recovery case, exact created VM and report name, internal state and server match, checks controller ownership and deletes with a UID precondition. The controller lookup is specific to execution-engine. There is no equivalent backend replacement or boot identity check.
- `suite/regressions.py:21-27,55-87` grants then revokes Manager, publishes A and B, rejects an invalid candidate and checks B after engine replacement. It polls serving status before invoking. `suite/scenarios.py:186-193,216-228` checks the invocation result and session separately from the current publication. The Java fixture echoes release and input only (`suite/fixtures/RegressionConfiguration.java:21-25`).

## Key Components

Cloud paths below are relative to ../loomspan-cloud.

- `docs/runbook-k3s.md:105` and `platform/deploy/k3s/README.md:142,248-271` distinguish the one-time seed from the mounted settings. The documented writer is a temporary authorized management pod mounting the writable config subdirectory. It writes a sibling file owned by 0:10001 with mode 0640 and atomically renames it to cloud.yaml. The backend reads its directory read-only, reloads reloadable every two seconds and takes startup changes on restart. Reconcile reads the current timeout policy through a temporary inspector.
- `suite/authenticated.py:25-39` supplies only startup settings. Cloud `platform/deploy/k3s/cloud.example.yaml:15-23` includes reloadable quota defaults and application overrides. `platform/internal/cloudbackend/application_quotas_rest.go:8` and `application_quotas.go:13-60` expose /quotas with Manager permission. manualUploads, retainedEngineTraces and eligiblePackHistory carry string effectiveLimitBytes separately from changing usage measurements.
- In that same cloudbackend directory, `application_memberships_rest.go:11-48` and `application_memberships.go:30-39` expose /members with email and role. `variables_rest.go:14-62` accepts name and value, while `application_operations.go:253-297` lists only name and configured for Managers. Listing cannot establish the recovered plaintext value.
- `invocation_history_rest.go:9-26`, `application_history.go:510-512` and `invocation_log.go:9,32-41` expose /invocation-history with entries, nextCursor, timestamp, skill, arguments, caller, interface and routing decision. Engine selected records routing. They omit session ID and result. `invocation_history_integration_test.go:112-139` shows even unsuccessful calls can record selection. Raw arguments and caller details can be sensitive.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Guest boundary | `suite/virtual.py:37-92` verifies labelled container identity, image, isolation, KVM device, cluster and single ready node UID/version. `suite/guest.py:7-12` uses container-loopback SSH with the guest kubeconfig. VM commands verify resources separately from node readiness. |
| Disk and boot | `suite/boot.sh:8-18` creates SSH keys, formats /lab.raw from /guest and execs QEMU with -no-reboot. Re-entering the container entrypoint repeats initialization. `suite/Dockerfile.guest:10-27` enables networking, SSH, iSCSI and K3s at boot. `suite/local.py:177-194` restarts only the K3s service during guard preparation. |
| Authentication | `suite/authenticated.py:175-198` stages a binary and newly generated state into a restartPolicy Never issuer Pod with emptyDir. `suite/guestapi/main.go:29-31,83-108` reads /run CA files and execs test-issuer for token minting. A newly initialized issuer would change trust and signing identity. |
| Transient dependencies | `suite/local_install.py:60-87,108-120,317-331` puts certificates and receiver keys in /run, creates a network namespace, routing rules and transient systemd unit, and creates persistent Kubernetes DNS configuration. Guest reboot loses the volatile files and network setup. The suite has no boot restoration action for these fixtures. |

## Existing Tests and Fixtures

`tests/test_local_install.py:16-25,87-116,168-314` covers dispatch, dependencies, boundaries, identity drift, credentials, controllers and delete preconditions. `tests/test_regressions.py:15-159,253-327` exercises membership, publication, recovery and selection. The live guest test at `tests/test_local_install.py:352` uses the opt-in prerequisites at `CLOUD.md:86-100,194-196`. No existing suite test follows an installed application across an actual guest reboot or a reloadable setting change.

## Dependencies and Operational Constraints

`suite/virtual.py:17-24,69-92` checks Linux x86-64 Docker, KVM, six CPUs, 9 GiB available memory and 36 GiB disk before provisioning. The guest runs without external networking or host mounts. Neither a connected cluster nor a running guest was accessed in research.

## Historical Context

416739f introduced the regression scenarios, 218717e added the packaged installation and 248f254 added fault recovery. The prior Ticket 07 research on network probes explains why the isolated receiver and CA are needed. The current installed fixture already supplies these during initial installation.

## Open Questions

Source inspection does not establish the timing of Longhorn remounts, K3s workload identity changes or protected execution after a real reboot. Those outcomes have no live evidence in the existing guest tests.
