---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 1286c7788c7fdc9a5a4d2ab09ee1058aa904491b
ticket: ai/thoughts/tickets/03-2026-12-18-outbound-network-qualification.md
tags: [cloud, qualification, k3s, outbound]
---

# Outbound network qualification research

## Research Question

Which of the six release gates have observations for the selected build, what do existing checks establish, and where are execution or evidence prerequisites missing?

## Summary

The supplied guest report identifies the same build as the candidate report. It demonstrates isolated preparation, two TCP controls and packaged engine readiness. It never reached installation. The suite also defines authorized site workflows, but neither a workflow definition nor successful offline tests demonstrate release behavior. All six Cloud gates remain open. The suite ticket separately requires implemented checks, passing available local checks, controlled integration tests, safety and reporting demonstrations and a clean independent automated review.

## Repository State

At 2026-12-18T11:38:54-08:00 main was two commits ahead. Only the supplied 03 ticket had pre-existing edits. Cloud paths below refer to sibling `../loomspan-cloud` main at `ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691`. Its future document and untracked tickets were untouched. This investigation used local files and history only.

## Current Behavior and Data Flow

- `suite/__main__.py:29-45` dispatches named Cloud cases under a lock and prints the private report path. `suite/runner.py:134-199` separates local execution from ordered site actions. A site exception ends the sequence, records unmet for Missing or fail otherwise, and releases owned allocations in reverse order. No six-gate case exists.
- `suite/release.py:75-95` binds Linux host installer version, bundle digests and consistent workload image references. `suite/candidate.py:177-218` distinguishes published pins from successful checkout builds and rechecks candidate metadata, receipt, image indexes, archive digests and platform identities. Checkout evidence includes input fingerprint, commit, framework and candidate. Local published archives have separate pins (`suite/local.py:42-57`). Version alone omits these distinctions.
- `suite/cloud.py:102-140,160-191` requires an explicit matching public control hostname, pinned context, profile, cluster and Ready node set. Attach is shared and read-only. Other cases start on one node with a matching allocation annotation. Site responses bind run and cluster. Inventory collects per-node UID, architecture, native/emulated execution, K3s, kernel and runtime with IPv4 and ingress facts (`suite/cloud.py:193-245`). Infrastructure inspection requires enforcing policy and reachable controls (`suite/cloud.py:80-99`).
- `suite/cloud.py:475-548` checks replacement release consistency and distinct allocations, verifies inputs before claims, and checks attach identity and serving state without invocation. Fresh installation checks health around publication. Health includes policy, image, workload placement, trace projection and encrypted storage bindings (`suite/cloud.py:328-472`).
- `suite/report.py:12-37` persists literal suite Error messages and masks other exceptions. Unmet, running, failed or unsuccessful cleanup can fail an entire report. Skips alone do not. Local dependencies allow independent steps to continue (`suite/local.py:511-530,553-589`). Neither report status nor a skipped step establishes individual gate coverage. There is no dedicated private-path incident record or cross-report qualification index.

## Key Components

Cloud source evidence follows.

- `platform/internal/engineguard/rules.go:8-28` emits an inet OUTPUT chain with default drop. It drops non-IPv4, allows established replies and loopback TCP 8443, drops local destinations and TCP/UDP 2049, allows designated DNS on 53 and optional ingress TCP 443 before exclusions, then allows remaining TCP/UDP. The ingress exception is address and port specific. Rules alone do not show a downstream translated destination or application authorization.
- `platform/internal/engineguard/profile.go:154-158` derives the revision from rule bytes and truncates the selector to 60 characters. `platform/internal/engineguard/cni_linux.go:58-101` validates devices and address, loads rules on ADD, verifies the chain and writes a loopback marker. `execution-engine/src/main/docker/guard-launch.sh:1-8` compares a full lowercase hex fingerprint to that marker before executing Java. Pod failure alone cannot establish which stage stopped.
- `platform/deploy/k3s/manifests/engine.yaml:18-63` selects runtime, explicit DNS, security settings and mounted identities. `execution-engine/src/main/docker/snapshot-readiness.sh:4-21` uses a client certificate and Console key against a local instance snapshot. `execution-engine/src/main/java/ai/loomspan/cloud/engine/EngineClientIdentityConfiguration.java:181-190,207-213` restricts the readiness identity to local snapshot access. Transport reachability and credential rejection are distinct observations.

## Affected Areas

| Gate | Current behavior and evidence |
| --- | --- |
| 1. Private | `suite/local.py:356-387` runs positive and guarded BusyBox HTTP requests to local fixtures on 8080 and 2049. Any failed guarded wget satisfies that part. This lacks receiver correlation, authentication discrimination, UDP, IPv6/mapped, real NFS and broad destination or cross-node coverage. |
| 2. Public | Cloud `platform/cmd/loomspan-cloud/probe.go:30-86` checks private and NFS TCP dials, explicit DNS and HTTPS HEAD. It accepts guarded permission errors or timeouts. It records no receiver-confirmed non-HTTP TCP or non-DNS UDP exchange. |
| 3. Platform | `suite/local.py:389-438` tests packaged readiness with temporary certificates and emptyDir. `suite/smoke.py:43-84` stages a pinned pack, validates publication and checks invocation result and session. These do not compare caller identities, backend downtime, public ingress authorization or remount behavior. Cloud `platform/deploy/k3s/manifests/retention.yaml:23-43` defines the worker with trace and TLS mounts. Its completion is absent from the guest evidence. |
| 4. Inputs | Cloud `execution-engine/src/test/java/ai/loomspan/cloud/engine/TenantVertexPolicyTest.java:90-193` covers effective credentials, variables, file/URI alternatives and ambient credentials. No suite record links each enabled client to initialization and credential tests or correlates redirects, DNS changes, translated destinations and a newly vetted extension. |
| 5. Startup | `suite/rehearsal.py:53-153,198` covers preparation interruptions, worker admission, maintenance and restored application checks. It does not observe Java absence across runtime faults, customer-directed initialization traffic or first private attempts across both controller states. |
| 6. Operability | `suite/cloud.py:301-326,578-609` separates check from node verification and dispatches compose, failed operations, retries, worker, maintenance and replacement workflows. Cloud `platform/deploy/k3s/network_preflight.go:26,101,167-183` separates inventory, services and running probes. Suite IPv4 inventory rejection alone cannot demonstrate installer rejection of IPv6-only or dual-stack inputs. Both architecture bundles do not establish execution on both architectures. |

## Existing Tests and Fixtures

- Private reports under `~/.loomspan-suite/reports/` identify checkout candidate `97b317593bfb96d9cce3ac693f3adca8`, version 1.0.0-beta.10, at the Cloud revision above. Guest `e4da667f0df5874311c35fe75ccb04bd` passed 16 steps through offline preflight. Auth and public control were unmet. Verify-nodes, Initialize and smoke were blocked. Overall status was fail. No site execution was inferred.
- `tests/test_cloud.py:436-551,570-661` exercises opt-in, workflow ordering, policy weakening, diagnostics, cleanup, maintenance, recovery and source selection with controlled inputs. `tests/test_local.py:21-140` covers local isolation, capacity, cleanup and exact negative preflight diagnostics. `tests/test_live_cloud.py:68` is a separate guest test. None of these runs was triggered during research.

## Dependencies and Operational Constraints

`suite/environment.py:102-149` provisions one or more Docker K3s nodes for fixtures. `suite/local.py:496-509,542-550` instead provisions one isolated KVM guest with cached images, four CPUs, 7 GiB RAM and 24 GiB disk. The local configuration excludes site operators and external controls. `CLOUD.md:151-185,313-363` describes designated external prerequisites and the private site operator contract. Its public HEAD opt-in supplies no independent authorization for additional receivers. No authorized external targets were supplied for this investigation.

## Historical Context

Suite commits `8223d41` and `1286c77` introduced fixture environments and installer workflows respectively. Cloud history at `82ac7d0`, `ai/thoughts/tickets/2026-12-16-outbound-network-protections.md:287-361`, distinguishes representative paths and supported topologies. Its companion research `ai/thoughts/research/2026-12-16-outbound-network-protections.md:588-688,871-910,1028-1107,1242-1255` describes controlled receivers, startup races and prototypes. Its earlier direct Java launch description predates the current marker check. Those experiments carry no release credit for this candidate.

## Open Questions

Which designated installations, receiver observations, enabled-client records and matching installer reports are available for future live qualification remains unverified. These gaps affect Cloud release evidence. The ticket already resolves how to treat them during local suite acceptance.
