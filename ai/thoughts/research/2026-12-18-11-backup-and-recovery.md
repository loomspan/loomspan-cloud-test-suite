---
date: 2026-12-19
repository: loomspan-cloud-test-suite
branch: main
commit: 11f5b6b16f6c6ce56ec5f970c120dc93b8681262
ticket: ai/thoughts/tickets/2026-12-18-11-backup-and-recovery.md
tags: [cloud, recovery, longhorn, postgres, kvm]
---

# Replacement cluster recovery research

## Research Question

Which parts of a consistent backup, replacement installation and application continuity check run locally today? Which operations belong to the installer, storage operator or designated test site?

## Summary

The local suite provisions a single disconnected guest. The designated recovery command delegates physical backup and restore to a site. Cloud's packaged recover command starts from existing detached Longhorn volumes and an already restored database. These interfaces leave backup capture, pairing and transfer outside the installer.

## Repository State

At 2026-12-19T11:46:02-08:00 the suite was clean and eleven commits ahead of origin/main. Retained candidate 97b317593bfb96d9cce3ac693f3adca8 from Cloud ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691 has bundles, images and a manifest under ~/.loomspan-suite/candidates. Cloud is at fc1de92da3d73ceef9c5d1656a7174cdbe6ae846 with an unrelated modification to ai/thoughts/future/data-extension.md. Committed differences from the candidate under platform/deploy/k3s, platform/cmd/loomspan-installer and platform/internal/cloudbackend are documentation only. References prefixed K3s below are relative to ../loomspan-cloud/platform/deploy/k3s. No sibling Framework checkout was present at ../loomspan-framework. This was read-only source investigation with no cluster or service contact.

## Current Behavior and Data Flow

1. `suite/runner.py:134-165` dispatches local maintenance and upgrade separately from designated recover. `suite/local.py:554-599,669-681,713-767` associates one VirtualMachine with a report, records releaseCredit=false for local authenticated work, stops on failed fixture stages and attempts destruction in finally. `suite/local_install.py:19-38,139-181` prepares the guest, verifies node protection before applying its eligibility label, then initializes from a config seed and hidden passphrase. The environment, fresh node UID and current resource version participate in promotion.
2. `suite/local_install.py:101-134` selects one Longhorn replica, an encrypted database PVC, a new ingress certificate and PostgreSQL Secret. It creates both config and passphrase files exclusively with mode 0600. `suite/local.py:289-349` generates new guest database passwords, configures TLS, creates roles anon, authenticated and loomspan_backend in the postgres database environment and verifies grants in a rolled-back transaction. This setup does not import a database.
3. `suite/local_maintenance.py:41-118,325-342` populates a generated application with Manager membership, a random variable and a confirmed staged publication. Persistence.verify compares exact application identity, status, membership, variable metadata, quotas, request receipt, current revision and paginated invocation rows. It invokes echo using a fresh nonce and expects the secret-derived result and a distinct session, then checks history grew by precisely that invocation. The object retains the original app and sensitive baseline in memory.
4. K3s `README.md:324-334,343-347` requires suspending loomspan-retention and draining active Jobs before stopping other writers. Go exits before the entire history filesystem including SQLite sidecars is captured. PostgreSQL preserves creation UUIDs and the variable-key check. Shared storage contains configuration and operator-recovery/variable-encryption-key. Both encrypted filesystems have off-cluster backups and the volume passphrase is preserved separately. Scheduled jobs resume after storage and backend readiness.
5. `CLOUD.md:662-669,697-698` and `suite/rehearsal.py:158-200` describe the site boundary. The suite requests quiesce-backup, checks empty writers and Pod state (terminal Pods and a restricted read-only keepalive are allowed), validates set IDs, component digest formats and matching nonempty SQLite inventories. It requests restore by set, checks the returned PostgreSQL descriptor, shared and history provenance and distinct detached encrypted rwx/rwo handles. The site supplies those descriptors. The suite never reads their backup bytes in this path.
6. `../loomspan-cloud/docs/runbook-k3s.md:74-87,110-118` requires fresh inventory, guard probes and promotion, replacement operator Secrets and original volume passphrase. `suite/cloud.py:290-302,582-591` passes the recovered handles to the installer. K3s `recover.go:81-151,165-201` checks preflight, inspects both volumes and residue before prompting, records UIDs and decimal byte capacities with empty ConfigDigest and Recovery inputs, then finishes bootstrap, checks the database and only then completes and deploys. First binding requires positive size, completed restore, encryption, matching access mode, nonmigratable and detached state. A retry can reuse an exact tracked binding. These checks do not establish a common backup timestamp. The separate empty-history option discards continuity.
7. K3s `recovery_credentials.go:13-68,126-169` validates the protected key file's ownership, permissions and canonical encoding via a temporary Pod, creates the variable Secret and checks the database using a backend Pod. Pod identity is checked during cleanup. K3s `README.md:347-365` describes fresh Console and TLS credentials, preserved variable key, SQLite validation and pending application restore after workload readiness. `suite/rehearsal.py:202-213` verifies handle digests, renewed credentials and retained data before the designated application check.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Bootstrap checks | `suite/local_install.py:215-249,269-317` compares the entire inputs object against initialization values including seed digest and literal 1Gi capacities. It checks passphrase, variable and Console Secrets, bindings, policy UID, deployment ownership, engine marker and privileges. Recovery records use different inputs and capacity representation. |
| Session lifetime | `suite/authenticated.py:180-205,361-379` creates a guest-specific issuer and CA, verifies the original owner control application and calls health again after the consumer. `suite/scenarios.py:47-103,110-131` uses a scoped transport and attempts application deletion in finally, even after failure. An unavailable source cannot satisfy that teardown. |
| Ownership | `suite/virtual.py:38-86` records guest, cluster and node identity and enforces Docker isolation. `suite/environment.py:173-204` rejects external environments, journals cleanup-pending, verifies resource scope and IDs, removes owned resources and an untagged owned image, then unlinks the journal. Backup archives have no lifecycle there. |

## Existing Tests and Fixtures

- `tests/test_cloud.py:157-171,641-656` simulates site descriptors, wrong backup and missing sidecars. `tests/test_local_maintenance.py:115,284,416` covers persistence, snapshots and an opt-in live single-guest workflow.
- K3s `recover_test.go:123,150,203,241,296,406,471,494` covers arguments, rejected volumes, binding retries, history, credentials, database checks, readiness and reconcile. These cases exercise installer behavior independently of local Longhorn backup transport.

## Dependencies and Operational Constraints

`suite/virtual.py:17-24,82-83` checks six host CPUs, 9 GiB available memory, 36 GiB disk and KVM for one invocation. The guest container has four CPUs, 7 GiB memory and no Docker network. /dev/kvm exists here. `suite/guest.py:7-12` runs commands over the container's loopback SSH. `suite/Dockerfile.guest:5-10` includes iSCSI, nfs-common and cryptsetup. `suite/local.py:31,492-509` installs pinned Longhorn v1.13.0 and checks the manager and CSI driver. These steps configure no external backup service. Candidate contents and host capacity were not live-tested.

## Historical Context

`ai/thoughts/research/02-2026-12-18-cloud-installer-integration.md:51,69` recorded designated recovery prerequisites. Suite commits 218717e, f3ec59a and 11f5b6b added disposable installation, maintenance and upgrade respectively. Cloud commit 4b5cb18 introduced installer recovery.

## Open Questions

The local code supplies no observed backup target, transfer bounds or full Longhorn restore timing for an isolated guest. The designated site evidence does not establish how those operations behave locally or how a mismatched but individually valid history volume is detected before serving.
