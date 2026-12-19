---
date: 2026-12-19
repository: loomspan-cloud-test-suite
branch: main
commit: 36e1fa50b3772d6b3de5686a6b6b0342d7b0ac21
ticket: ai/thoughts/tickets/2026-12-18-12-reusable-environments.md
tags: [local-install, kvm, ownership, reset, reuse]
---

# Reusable local Cloud environments research

## Research Question

Which lifecycle checks, stage identities, private inputs and cleanup guarantees survive between invocations of the local Cloud suite?

## Summary

The named Docker K3s fixture workflow and the local KVM installer share a journal and lock. Only the Docker fixture runner currently accepts a reusable name. A Cloud guest journal records VM and cluster ownership, while the installation, authentication and scenario checks rely on temporary files, live objects and separate reports. A surviving guest after interrupted cleanup has no Cloud resume operation.

## Repository State

At 2026-12-19T13:54:30-08:00 the working tree was clean on main, 12 commits ahead of origin/main. Research used local source and history only. The orchestrator identified retained candidate `97b317593bfb96d9cce3ac693f3adca8` from Cloud `ad6619c`. This document records that input without claiming a fresh validation. No sibling edits, live guests, existing clusters or external targets were involved.

## Current Behavior and Data Flow

1. `suite/__main__.py:26-98` parses independent named fixture commands, run and cloud. Only cloud regressions accepts scenario selection. The CLI takes one nonblocking per-user lock for the whole operation, prints the report path early, masks rejected arguments and translates SIGTERM into interruption. The functions called directly do not acquire that CLI lock. `suite/runner.py:46-60,113-130` separates shared and disruptive Docker scenarios, allows retention on failure and preserves named environments. Named inspect and reset dispatch to the generic Environment and fixtures, which expect Docker K3s semantics.
2. `suite/runner.py:139-177` dispatches selected regressions to the authenticated fixture and local-install to the installed fixture with all four cases. Retry, maintenance, upgrade and two-cluster recovery have separate selectors or runners. `suite/local.py:554-635,709-767` creates cloud-RUN, marks blocked stages, records evidence and times, stops the authenticated sequence on failure and attempts destruction of every guest created here, including on success. Local authenticated results carry no release credit.
3. `suite/local.py:637-679` uses a temporary directory and private checkout config for installation, requires both archives and amd64 and checks cached images before provisioning. `suite/candidate.py:177-218` verifies a passing build report, metadata checksum, release, receipt, index and archive digests. The base evidence contains candidate, checkout and Framework identities. `suite/local_images.py:88-121` derives separate guest images from issuer/control roots and the compiled executor, changes the engine wrapper and grace period, replaces lab.release and updates the network probe image. Base and installed image identities therefore differ.
4. `suite/virtual.py:37-95` provisions one isolated KVM container, registers K3s and imports pause. Its healthy status precedes all installer steps. Verification compares the server ID, labeled resource, image, host isolation and limits, kube-system UID and single Ready node identity and version. Commands verify running resources. VM verification itself has no journal status or external flag gate. `suite/boot.sh:8-18` generates SSH keys and formats the guest disk at container startup. Guest reboot and restarting the enclosing container have different effects.
5. `suite/local_install.py:19-47,96-186` orders tools, network, Prepare, issuer, ingress, certificates, control, workloads, administrator, storage and encrypted PostgreSQL before operator inputs, Check, verify-nodes, promotion and Initialize. Prepare already creates namespaces and RuntimeClass and checks stable UIDs on retry (`suite/local.py:262-287`). Check verifies nine infrastructure observations. Node verification expects exactly two simulated control requests, promotion requires an absent label and a resource version, and Initialize expects four cumulative requests. These are state-specific assertions.
6. `suite/cloud.py:380-488` and `suite/local_install.py:219-294,296-369` verify bootstrap ownership, credential bindings, policies, guard revision, current workloads, controller, storage and privileges. Installed setup reads the profile, captures identity and verifies ingress trust. Connection captures the engine instance. Health compares live identity, connection and issuer fingerprint against those captured values. Maintenance additionally compares container IDs, restart counts, boot ID and in-memory private snapshots including Secret contents (`suite/local_maintenance.py:142-184`). Those snapshots contain sensitive material.

## Key Components

- `suite/environment.py:14-75,156-199` stores name.json under private ~/.loomspan-suite with atomic replacement. A new random scope and partial journal precede creation. Generic verify normally requires healthy and checks aliases, with recovery for busy or dirty. Destroy refuses external ownership, records cleanup-pending, skips missing resources, checks names, labels and recorded IDs, removes by ID and checks the untagged guest image's ownership before removing it. The journal disappears last. A partial item without an ID is resolved by name and label.
- `suite/local.py:61-79,142-194,253-260` builds a temporary kubectl proxy pinned to the local Docker socket and container, writes a private network profile and copies it into the guest with the guard. Installer PATH and HOME point into the temporary directory. `suite/local_install.py:114-137,246-248` generates a private passphrase and initial config there. Credential verification later reads that passphrase to compare with the guest Secret. The VM journal has neither file.
- `suite/authenticated.py:151-167,176-204` builds guest tools from the sibling Cloud checkout and suite source. Normal issuer state uses emptyDir and restartPolicy Never. The persistent variant uses a guest path. `suite/guestapi/main.go:104-108` mints bearer tokens within the guest. `suite/authenticated.py:100-119,356-379` requires a new sales app followed by an existing-app response, then uses its ID as the preserved control around a scoped consumer. Repeating proof against the same installation would encounter the existing app.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Selection | `suite/regressions.py:16-17,62-87` groups membership and publication as applications. Isolation combines network and recovery. Network creates a dedicated namespace and runs qualification. Recovery deletes the pinned engine pod with a UID precondition and requires the current run's newly created VM (`suite/local_install.py:40-44,374-396`). |
| Scoped reset | `suite/authenticated.py:309-337` runs each application case inside `Scenarios.application`. `suite/scenarios.py:41-100,110-148,228-239` creates a randomized run/scenario slug, journals operations before creation, requires a new owner-prefixed identity and checks privacy. Finally it deletes only a confirmed app, polls up to 18 minutes for absence and checks the control. Lost create responses and failed reset block the session. That block is in memory and the report records unresolved or failed reset. |
| Reports and interruption | `suite/report.py:12-38` writes private per-run JSON, masks unexpected exceptions and fails pending, failed or retained cleanup as well as failed, unmet or running stages and failed reset. Skipped steps alone do not fail finish. Local authenticated completeness is enforced separately. A process death releases flock but can leave a running report and a VM marked healthy during later mutations. |

## Existing Tests and Fixtures

- `tests/test_environment.py:22-95` covers Docker topology, busy lock, stale readiness, interruption, cleanup retry and replacements. `tests/test_local_install.py:16-323` covers dispatch, blocking, boundaries, derived fixture identity, runtime drift, health, credentials and UID-guarded deletion.
- `tests/test_scenarios.py:79-235` covers independent apps, failure, drift, ownership and private evidence. `tests/test_regressions.py:253-327,403-441` covers selection and actions. `tests/test_local_maintenance.py:115-209,284-417` covers preservation, snapshots, replacement and reboot.
- The installer live test at `tests/test_local_install.py:358-361` requires LOOMSPAN_KVM=1 and LOOMSPAN_CANDIDATE. Existing coverage exercises disposable installation and within-run persistence. No test found for separate CLI invocations resuming prepared or installed KVM state. No tests ran during research.

## Dependencies and Operational Constraints

`CLOUD.md:84-113,151-192` documents prerequisites, installation evidence and fresh-VM retry. `suite/virtual.py:17-34,81-85` checks x86_64, six CPUs, 9 GiB available memory, 36 GiB free disk and KVM for provisioning. A running guest has four CPUs, a 7 GiB container limit and a 24 GiB sparse disk. Docker access exposes guest data. Retained builds and reports already outlive temporary work directories.

## Historical Context

Ticket 01 describes named K3s fixture reuse. Tickets 04 and 07 distinguish same-run authenticated fixtures from complete disposable installation. Ticket 05 scopes reset to scenario applications. Ticket 09 adds persistence during controlled disruptions. Commits 218717e, f3ec59a, 11f5b6b and 36e1fa5 respectively introduced installation, maintenance, upgrade and recovery. Ticket 12 was recorded in 47af3ea before those last three implementations.

## Open Questions

The current CLI defines no retained Cloud stage boundary, durable mapping from a VM journal to its last verified installation, or cross-process recovery semantics for uncertain creation and reset. The ticket leaves the exact preparation cutoff and inspection interface to planning.
