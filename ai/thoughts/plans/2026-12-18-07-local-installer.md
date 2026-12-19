# Local installer implementation plan

## Overview

- Ticket `ai/thoughts/tickets/2026-12-18-07-local-installer.md`
- Research `ai/thoughts/research/2026-12-18-07-local-installer.md`
- Run `python3 -m suite cloud local-install --config /private/local.json` to start a fresh installation, exercise all four regressions and destroy the VM.

## Current State

`suite/local.py` runs a disconnected negative rehearsal or a separate ordered authenticated fixture. `Fixture.actions` supplies its own claims, launcher and backend. `suite/cloud.py` Target.promote and Target.health provide verification patterns but assume a site and stock release. The retained checkout 97b317593bfb96d9cce3ac693f3adca8 corresponds to Cloud ad6619c. Preserve untracked ticket and research files including later tickets 08–12.

## Desired End State

Only a verified disposable VM with real Check, verify-nodes, Initialize, serving evidence and successful regressions can pass. Distinguish selected build from guest-only inputs, retain local-only scope and require cleanup. Existing commands keep their contracts.

## Scope

### In scope

Linux amd64 checkout archives, private config, disconnected single-node K3s, guest controls, installer orchestration, evidence, tests and documentation.

### Out of scope

Connected targets, host disks or networking changes, sibling edits, production fixes, publishing, hosted or public qualification, retry/reconcile/upgrade workflows and retention.

## Active Project Guardrails

None recorded.

## Impact and Risk Analysis

Network simulation must support actual guarded DNS, IP filtering and system TLS verification. Probe Pods have no extra trust mounts. A test executor and issuer trust are also absent in stock manifests. Editing deployments after bootstrap would invalidate first-start evidence. Installer state and credentials must remain private, and replacement must target the observed installer engine alone.

## Implementation Approach

Use a separate ordered fixture with Local and the existing report/finally lifecycle. Supply narrowly derived offline OCI inputs via the supported digest overrides, preserving binaries, guard launcher and probes. Keep the stock receipt immutable. Reuse pure verification and scenario logic without enabling connected site dispatch. Fail closed on a missing control or production incompatibility and report the exact stage.

## Phase 1: Disconnected prerequisites and inputs

### Changes

- [x] `suite/local.py` factor Local.network profile construction and installer argv/environment for reuse. Keep unused.invalid and existing behavior by default. Reuse verified imports, administrator preparation and restart, Traefik, cert-manager, Longhorn and encrypted PostgreSQL with TLS and grants.
- [x] `suite/local_install.py` add InstalledFixture and stage names. Use Fixture.tools and issuer, create independent management ingress TLS and PostgreSQL input Secrets and initial config matching Cloud initialize.go. Use only temporary private files. Provide an in-guest HTTPS listener at a synthetic allowed IPv4 via guest-local routing and CoreDNS exact hostname. Keep Docker network none and restricted QEMU. Avoid forbidden Service inventory entries. Require valid SAN, CA, DNS and real HEAD traffic, retain ordinary and guarded TCP controls.
- [x] `suite/local_images.py` derive verified platform images locally by appending a layer for public certificate roots (issuer and simulated control) and the engine executor from `suite/regressions.py` compile_fixture and WRAPPER with PATH and scenario grace as needed. Never include private keys. Recompute config, diff IDs, manifest and reference, import and verify containerd and CRI identities. Set ProbeImage before guard preparation. Record base, additions, hashes, sources, config differences and effective identities separately, including test tools and guest dependencies.
- [x] `tests/test_local_install.py` cover image integrity, identity separation and control configuration.

### Automated verification

- [x] `python3 -m unittest tests.test_local_install tests.test_local -v` proves defaults and rejects mismatches.

### Optional developer checks

None.

## Phase 2: Installer and first start

### Changes

- [x] `suite/runner.py` add local-install to CLOUD and run_cloud, routing checkout selection to `suite/local.py` run_local with an exclusive installer path and all CASES. Keep CLI selection restricted to regressions. Require verified archive inputs before VM creation. Persist ordered stages and checks, identify blockers, fail incomplete runs and cleanup errors, mark releaseCredit false and connected gaps explicit.
- [x] `suite/local_install.py` run packaged prepare and Check with all nine observations verified, verify-nodes and compare exact revision output before UID-checked resourceVersion promotion and readback. Use `suite/cloud.py` terminal on the guest-bound installer wrapper environment with fresh private passphrase and supported Initialize options. Require successful deployment completion. Never print raw subprocess output or Secrets.
- [x] Reuse Target.health checks via guest adapter or factored predicates in `suite/cloud.py`. Compare rendered egress, isolation policies, admission, guard revision, node, workload readiness, effective digests, certificates and origin. Match complete bootstrap facts against actual PVC, PV, Longhorn UID, encryption and access modes, share service and trace-only NFS projection. Check immutable storage key against input, variable key and paired console keys against expected ownership, markers and values privately. Verify migrations, engine instance and mTLS communication.
- [x] `suite/guestapi/main.go` support guest ingress requests with verified CA, SNI and Host at the Traefik ClusterIP, preserving fixed paths, redirect refusal and existing transport. Reuse Fixture.proof, JWKS fingerprint and Session against this endpoint.
- [x] `tests/test_local_install.py` exercise ordering, deployment drift, credentials and secret-safe failure paths.

### Automated verification

- [x] `python3 -m unittest tests.test_local_install tests.test_authenticated tests.test_regressions -v` proves rejection before promotion and detection of incomplete first start.

### Optional developer checks

None.

## Phase 3: Regressions and repeatability

### Changes

- [x] `suite/local_install.py` reuse Local.qualify and `suite/guest_checks.py` sockets with real guarded controls without changing installed policies or eligibility. Reuse Fixture.followup, case and regressions with installed health/session overrides. Never call fixture claims, engine_probe, backend or start_engine.
- [x] Implement replace against the single ready execution-engine Pod after VM and Deployment/ReplicaSet ownership checks. Delete with UID precondition, wait for controller replacement, new UID and connected instance, unchanged release, backend, bindings and issuer. Use `suite/regressions.py` publication restoration and first B invocation unchanged. Bound polling and preserve failed and blocked evidence.
- [x] `tests/test_local_install.py` add offline and gated GuestLive coverage. Document invocation, setup, fixture provenance, limitations, failures and cleanup in `CLOUD.md` and link from `README.md`.

### Automated verification

- [x] `python3 -m unittest discover -v` passes offline with live gates unset.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_install.GuestLive -v` proves two independent successes and failure cleanup.

### Optional developer checks

None.

## Test Strategy

Use focused offline mutations and a gated KVM test for the actual installer and restoration. See companion testing plan.

## Acceptance-Criteria Traceability

| Criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| Clean install and blocking | InstalledFixture stages and CLI | ordering and missing control, GuestLive |
| Working installation | health, proof and bindings | drift mutations and live HTTPS |
| Existing regressions | installed session and replace | CASES and first invocation |
| Repeatability and containment | run_local evidence and finally | two runs, negative run, sentinel and offline dispatch |

## Risks and Rollback/Recovery

Bound waits, abort on identity drift and destroy only the owned VM in finally. Surface cleanup failures for inspection by run name. Discard temporary inputs and rerun from a new VM. Keep retained candidates, unrelated resources and sibling checkouts intact. Removing the new dispatch restores prior selection.

## Implementation observations

The guard inventories all node IPv4 routes, including local addresses. A
development guest with a synthetic address on node loopback failed guard
preparation and was destroyed. The fixture now runs the receiver in a
separate guest network namespace. Its private gateway provides a default
route for that destination alone. The guard inventories the private veth
addresses and its protected ranges remain unchanged. The packaged helper
only supports the guarded runtime in loomspan-engine. The installed egress
policy selects all Pods there, so ordinary socket controls and the echo
receiver use a separate restricted namespace while the guarded sender runs
in loomspan-engine. Longhorn defaults to one replica in this single-node
fixture. All changes remain inside the isolated VM.

## References

Ticket and research above, `suite/virtual.py`, `suite/authenticated.py`, `suite/cloud.py`, `tests/test_regressions.py` and read-only `../loomspan-cloud/platform/deploy/k3s` installer sources and manifests.
