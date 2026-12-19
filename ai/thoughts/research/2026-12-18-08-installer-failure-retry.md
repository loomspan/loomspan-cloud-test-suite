---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 218717e93e3d6f5617b8a92a1611caa4dff2403c
ticket: ai/thoughts/tickets/2026-12-18-08-installer-failure-retry.md
tags: [installer, bootstrap, retry, k3s]
---

# Local installer failure and retry research

## Research Question

Where do the nine requested faults and repeat operations enter the packaged installer, what survives them, and which observations distinguish the cause and recovery?

## Summary

Ticket 07 performs a single successful Initialize per disposable VM. Missing issuer and network failures precede bootstrap. Storage provisioning occurs inside checkpointed bootstrap. A structurally valid PostgreSQL Secret can pass preflight even if login fails or the server is offline. In those cases the backend retries during rollout after bootstrap completes. The installer identifies pending deployments while the backend reports database reasons separately.

## Repository State

At 2026-12-18T20:12:39-08:00 main was seven commits ahead of origin/main. Only the supplied ticket definitions 08 through 12 were untracked. The supplied candidate ID is `97b317593bfb96d9cce3ac693f3adca8` from Cloud `ad6619c`. The sibling checkout was at `fc17d8a99f224536555b6143b949c55a05cbfbd7`. Comparing these revisions showed only README changes under platform/deploy/k3s and no changes under platform/cmd/loomspan-installer or platform/internal/cloudbackend. Cloud references below are relative to `../loomspan-cloud/platform/deploy/k3s/` unless specified.

## Current Behavior and Data Flow

- `suite/runner.py:134-149` and `suite/local.py:554-641` select local-install, enforce checkout-only candidate configuration, require both offline archives and amd64, and create a fresh isolated 4 CPU, 7 GiB, 24 GiB VM named from the report ID. Installed mode requires the complete regression selection and grace setting.
- `suite/local_install.py:19-38,49-127` sequences fixture services, a simulated HTTPS receiver, single-replica Longhorn, encrypted database and input Secrets. The database is a separate default-namespace Deployment with its own claim. `suite/local.py:302-350` tests TLS and the backend role before initialization. The management Secret contains the password and CA. The seed and passphrase files use mode 0600.
- `suite/local_install.py:129-172` checks nine prerequisites, verifies nodes, promotes with a resource version and runs Initialize with two 1Gi requests and pinned images. The receiver file must contain exactly two HEAD markers after verification and four after Initialize. This is cumulative across invocations. `suite/local.py:253-260` restricts the process environment and verifies VM identity. `suite/cloud.py:24-73` recognizes exact probe failures, privately captures PTY output, sends a single password only with echo disabled and kills the process group if still running during cleanup. There is no checkpoint-triggered interruption in this helper.
- `suite/local.py:588-607,671-712` persists running and terminal steps, stops authenticated execution on first unsuccessful stage, marks dependencies blocked and destroys a created VM in finally. The default Initialize check collapses nonzero exit or missing final success text into deployment-incomplete. Local reports currently have no expected-fault classification.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Missing issuer | Cloud `check.go:62-92,255-265` inspects the named ClusterIssuer and readiness. `initialize.go:375-417` returns the first unverified prerequisite with status, name, resource and detail before persisting state. Certificate requests are also dry-run through admission. |
| Network protection | Cloud `network_preflight.go:22-95,167-177,207-244` distinguishes guard eligibility, control and guarded probe failures, admission and stale results. `initialize.go:36-54,81-89` runs preflight before reading bootstrap state and installs engine egress before credentials or storage. Connected `suite/rehearsal.py:9-53` pairs temporary Pod mutations by UID, compares snapshots and restores private connectivity through a site adapter. Local VM execution has no such site call. |
| PostgreSQL offline and bad password | Cloud `initialize.go:487-514` checks selected Secret keys. `../../internal/cloudbackend/startup.go:344-385` retries connections with bounded backoff and logs database stage with SQLSTATE, connectivity/login/TLS guidance or timeout. `cli.go:177-187`, `deploy.go:132-155` and `rollout.go:43-65` wait after bootstrap. A rollout timeout lists pending deployments without proving why. `README.md:120-131` documents correction followed by closed-stdin Reconcile on completed bootstrap. |
| Insufficient storage | Cloud `initialize.go:263-307` validates quantity syntax and positivity. `bootstrap_storage.go:48-95,191-206,230-251` creates and records a class and claim, waits up to 180 seconds for Bound, then checks PV and Longhorn identities. `bootstrap_objects.go:196-204` names resource and wait condition. `kubectl.go:43-53` categorizes command failure. Neither a wait failure nor invalid quantity alone establishes capacity exhaustion. |
| Interruption and partial creation | Cloud `initialize.go:44-73,90-168` persists state after the initial prompt, then advances through protected credentials, seed, history and shared bindings and Jobs, projection, Console keys and certificates. Completion precedes seed cleanup. `bootstrap_state.go:89-96,131-190,212-249,262-302` tracks ordered entries and ownership by state UID. An object created before its checkpoint can be accepted only at the next expected position with matching ownership and settings. `README.md:120` specifies identical inputs and seed, skipping the prompt after the passphrase Secret is recorded. |
| Conflicts | Cloud `bootstrap_state.go:85-87,212-249,262-305` rejects missing recorded objects, mismatched identities, out-of-order resources and untracked TLS residue, directing inspection and restoration. `initialize.go:49-52` rejects changed recorded inputs. `bootstrap_storage.go:278-303` identifies terminal initializer Job failures separately. `README.md:343` warns against editing recorded state to accept drift. |
| Repeat after success | Cloud `initialize.go:158-168,193-196` skips creation of the completed seed and handles cleanup. `deploy.go:132-155` compares the deployed mission timeout policy and directs Reconcile if incompatible, otherwise reapplies routing and deploys. `cli.go:177-187` emits the ready URL only after success. This source path supports compatible repeat initialization. No live repeat was observed in research. |

## Key Components

- `suite/local_install.py:205-239,259-311` validates immutable completed bootstrap inputs, unique record names, credential ownership and contents, policy UID, three named bindings, Retain and encryption references. The complete-record checks assume all entries exist. Checking named claims alone does not enumerate unexpected additional claims.
- `suite/authenticated.py:100-123` verifies authentication, owner creation, idempotent lookup and nonowner denial. `suite/regressions.py:55-86` publishes versions A and B, verifies echo invocations and confirmed state across a rejected publication and optional engine replacement. These are separate observations from installer readiness.

## Existing Tests and Fixtures

`tests/test_local_install.py:16-115,192-315,351-410` covers dispatch, blocking, evidence boundaries, drift, credentials, controller replacement and opt-in guest execution. Cloud `initialize_test.go:159,227,379,421,471,547,564` covers preflight, storage, retries, state faults and Job failure or change with fixtures. Neither suite path currently demonstrates a live interrupted local bootstrap and authenticated retry.

## Dependencies and Operational Constraints

`CLOUD.md:86-99,151-194` describes KVM, cached local inputs, Go, JDK 21, trusted checkouts, derived guest images, simulated connectivity, cleanup journals and absence of release credit. No external targets, existing clusters or live services were accessed during research.

## Historical Context

Commit `218717e` introduced the Ticket 07 guest installer after `416739f` added local regressions. Ticket 02's connected retry dispatch in `suite/cloud.py:591-597` calls `suite/rehearsal.py:56-72`, which interrupts node administration and validates template backups. That interruption occurs outside Initialize.

## Open Questions

The exact Longhorn capacity diagnostic and elapsed time to backend database evidence on the retained guest candidate are unobserved. The source distinguishes bootstrap completion from deployment readiness, but installer text alone does not establish a specific database or provisioning fault.
