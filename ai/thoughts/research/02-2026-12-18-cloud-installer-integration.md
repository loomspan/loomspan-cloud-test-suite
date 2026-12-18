---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 8223d4126b70581ab25fc776814371524abcd424
ticket: ai/thoughts/tickets/02-2026-12-18-cloud-installer-integration.md
tags: [k3s, cloud, installer, recovery]
---

# Cloud installer integration research

## Research Question

What does a successful suite installation establish today, and what observable contracts does Cloud expose for release verification, reuse, maintenance and recovery?

## Summary

The suite verifies a versioned fixture marker on Docker K3s. It has no Cloud release input, installer invocation or application client. Cloud separates administrator preparation, kubectl setup, read-only observations, live candidate verification and the three deployment operations. The existing internal Docker network and disabled DNS and ingress leave prerequisites unmet even for a local hostname.

## Repository State

At 2026-12-18T09:01:59-08:00 main was one commit ahead with only pre-existing edits to tickets 02 and 03. Cloud paths below are relative to sibling `../loomspan-cloud` at ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691 on main. Its unrelated future document was modified. This is source evidence, independent of any particular distributed release. Research performed no live operations.

## Current Behavior and Data Flow

- `suite/__main__.py:18-61` serializes operations under a lock. Only run produces a Report. Standalone install calls fixtures directly. Selection expands dependencies and groups shared scenarios together. Each dedicated scenario gets a separate environment. Named reuse rejects dedicated scenarios and failure retention (`suite/runner.py:20-53`).
- `suite/runner.py:56-112` prepends fresh, records blocked steps and provisions the maximum required node count. Named environments with no marker can receive a fixture installation. A verified marker skips fresh. Missing maps to unmet, other exceptions to fail. Setup failure blocks dependents. Shared busy fixtures reset after exercise. Named environments survive, new environments are destroyed unless retained after failure (`suite/runner.py:113-131`).
- `suite/environment.py:89-100,156-174` checks the server, cluster and fixture identities before recording external attachment. Verification compares the entire live observation to saved state. Adding a worker or changing kubelet version changes this identity. External targets cannot be destroyed. `suite/docker.py:82-97` observes kube-system UID and Ready node names, UIDs, roles and versions. `suite/fixtures.py:20-34` checks a ConfigMap UID and version, with no workload, storage, endpoint or release checks.
- `suite/environment.py:102-154` creates an internal bridge and privileged containers using cached images, Flannel on eth0 and overlayfs. Server disables Traefik, ServiceLB, CoreDNS, metrics and local storage. Only pause is imported. `suite/docker.py:8-9,33-61` pins versions, uses the local Docker socket, captures streams with a 60-second timeout and runs kubectl inside the server with fixed kubeconfig and default namespace.
- `suite/report.py:12-37` exposes literal suite Error reasons, masks other exceptions and fails unfinished, failed, unmet or retained runs. Step results are saved before cleanup. No installer diagnostics are currently collected.

## Key Components

Cloud checkout references follow.

- `docs/runbook-k3s.md:7-31,45-52` separates Linux administration and node architectures. Users authenticate archive checksums, verify the installer version and check each node binary against its sidecar. `platform/internal/buildtool/installer_bundles.go:27-30,245-265,311-319` packages runbooks, examples, manifests, guard and checksum alongside workload-images.json with schemaVersion, cloudVersion, backend and engine. Multi-platform index references and the image actually selected on each node are distinct observations.
- `docs/runbook-k3s.md:35-52` requires IPv4, ServiceCIDR, Flannel CNI 1.0.0, containerd v3, runc, NetworkPolicy, NodeRestriction and trusted host administration. The private profile binds candidate names to UIDs, approved DNS and CIDRs, routes, translations, private TCP and NFS controls, independent public HTTPS HEAD and a trusted digest probe image. Local ingress needs no callback. Root preparation requires standard K3s paths and trusted ip, nsenter and nft executables. `platform/internal/engineguard/prepare_linux.go:125-235` installs the chain and reports a revision before K3s restart. The rules hash and 60-character label selector differ from the binary checksum (`platform/internal/engineguard/profile.go:154-158`).

## Affected Areas

Paths in this table are under Cloud `platform/deploy/k3s/`.

| Area | Current behavior and evidence |
| --- | --- |
| Prepare | `cli.go:146-156` exempts prepare from profile loading. `prepare.go:15-58` applies both namespaces and the guard RuntimeClass, checking restricted engine admission and class shape. |
| Check | `check.go:26-73` reads Traefik and route CRD, Longhorn CSI, API and manager, certificate API and issuer, guard class and inventory. Exit zero can include explicit unverified live checks. |
| Candidate promotion | `cli.go:166-175` prints eligibility after verify-nodes. `network_preflight.go:26-97,167-181` checks inventory before and after per-node control then guarded tests. Candidates may lack labels. Deployment requires matching labels. The administrator rechecks UIDs before labeling. |
| Probe effects | `network_preflight.go:183-253` dry-runs then creates temporary node-bound pods in management and engine namespaces with UID-based cleanup. Failures can name node, role and revision, private, NFS, DNS, public HTTPS or sandbox path. A failed control leaves protection inconclusive. |
| Deployment ordering | `initialize.go:375-422` includes network preflight. `recover.go:81-142` invokes it before prompting and finishing. `reconcile.go:17-44,82,124-151` verifies installation before policy drain. Temporary probe writes are distinct from durable state and routing changes. |
| Runtime | `manifests/backend.yaml:7` and `manifests/engine.yaml:7-18` specify one replica each and engine RuntimeClass loomspan-guard. Cloud runbook lines 117-130 cover claims, certificates, rollouts, retention, Console connection and discovery. Readiness alone gives no publication evidence. |
| Recovery | `README.md:352-391` requires quiesced history including SQLite sidecars, matching Postgres and encrypted RWX shared and RWO history backups, preserved passphrase and original protected variable key. Replacement uses detached restored volumes, fresh inputs, new internal certificates and Console key. |

The runbook's general maintenance statement at `docs/runbook-k3s.md:82` is broader than Check and Prepare in code. Lines 68-78 give the actual prepare, check, verify-nodes and operator input sequence. Lines 82-84 cover removing eligibility, preserving policy UID, repeating preparation after upgrades, recreating the pod for changed rules and rolling back matching files, policy, probe and image. Running sandboxes retain old rules.

## Existing Tests and Fixtures

`tests/test_runner.py:17-112`, `tests/test_report.py:30-71` and `tests/test_live.py:23-89` cover fixture selection, isolation, reuse, stale identity, failure, redaction and cleanup. No Cloud bundle or recovery is exercised. Cloud `platform/deploy/k3s/network_preflight_test.go:15,64,109,158,188` covers guard failures, revision maintenance, promotion, admission and launcher behavior. Its `phase1-acceptance/verify.py:32,637,678-707` stages a ZIP under /api/cloud/v1/applications/{namespace}, checks validation, publishes selectedRevisionId and checks echo result and session. This uses milestone-specific packs and instrumentation. It does not establish their availability in a release.

## Dependencies and Operational Constraints

Cloud `docs/runbook-k3s.md:25-31,73-78,94-115` requires a named context, Traefik 3.8+, Longhorn 1.13+, encryption, NFSv4.1, cert-manager, trusted issuer, ingress TLS, designated Auth and migrated database inputs, accessible images and durable storage. `platform/internal/credentialprompt/prompt.go:50-55` requires an interactive terminal for hidden input. Local verification authorization covers disposable K3s only, excludes existing clusters, production and external targets, and excludes reading secrets. Independent public controls, hosted dependencies and protected restore inputs therefore lack live evidence here.

## Historical Context

Commit 8223d41 and `ai/thoughts/plans/01-2026-12-18-disposable-k3s-environments.md:18,27` scoped the initial runner to fixture identity. Cloud 82ac7d0 introduced network isolation. `README.md:119-139` describes planned release evidence and an archived milestone, distinct from the current runner.

## Open Questions

No selected release, independently authenticated bundle hashes, designated infrastructure, release-compatible deterministic application or matched backup set was supplied for research. Native versus emulated architecture coverage, upgrade and rollback compatibility, and recovered publication behavior remain unobserved.

## Development build selection follow-up

The developer confirmed Cloud has no published releases yet. A checkout is
the current input and a separately selected published version will serve as
a baseline for component tests. Both paths use identical installation checks.
At Cloud ad6619c, platform/VERSION is 1.0.0-beta.10 and the Framework lock
selects a46d1f65a5f4d0f5683fd444845e18db976a7927 available locally.
platform/scripts/build-cloud.sh materializes that pin, verifies the engine,
runs the browser and Go tests and builds amd64 and arm64 Linux backends.
The plain installer at the end of that script prints development and is
unsuitable for qualification. The hosted Framework acquisition test
(platform/internal/buildtool/release_framework_fetch_test.go) uses git
archive HEAD and requires a real Git snapshot including .github.

Use Cloud platform/deploy/k3s/README.md's prepublication flow. workload-images
uses disposable local Buildx and a loopback registry, validates OCI indexes,
pulls both architectures and verifies payloads. installer-bundles verifies
the receipt beside the archives and links both installers to its digests
under canonical GHCR names without publication. Preload those references
from the matching OCI archives on designated nodes. local-images.sh targets
a host K3s cluster and is excluded from this verification. No published
version or externally hosted test endpoint is required for the local build.

## Local provisioning follow-up for AC13–15

The developer's earlier full setup is documented in Cloud
docs/deployment/local.md and ai/thoughts/future/documentation-roadmap.md.
The December storage rehearsal used host systemd K3s, a real Longhorn
installation with iSCSI, dm-crypt and NFS 4.1, cert-manager and Traefik,
plus hosted Supabase. The archived networking lab at Cloud 82ac7d0 used an
internal bridge and a prototype guard. It did not qualify this installer.
A Docker K3s process alone lacks a systemd cgroup manager and shares the
host storage kernel. The current guarded runtime uses systemd cgroups
when it sees cgroup v2. Running the real storage stack on the development
host risks interacting with an existing installation. A separate kernel
and disposable virtual disk permit these checks without host changes.

Cloud platform/cmd/loomspan-cloud/probe.go and
platform/deploy/k3s/network_preflight.go require the ordinary and guarded
control pods to use configured DNS A records and a separate public HTTPS
HEAD receiver. The host is supplied in PublicHost. It must differ from
the installation hostname. The first IPv4 address must pass exclusion
checks and TLS must authenticate the requested hostname. No callback is
needed. In a fully isolated guest, expect verify-nodes to fail at control
DNS. An internal receiver can exercise private paths but cannot prove
public connectivity. A local PostgreSQL grant rehearsal likewise cannot
prove Supabase Auth, the JWT hook, consent RPC, code delivery or a real
application session. The designated setup is described in Cloud
docs/runbook-supabase.md and this repository's CLOUD.md.
