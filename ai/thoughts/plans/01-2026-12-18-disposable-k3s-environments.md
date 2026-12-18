# Disposable K3s environments implementation plan

## Overview
- Ticket: `ai/thoughts/tickets/01-2026-12-18-disposable-k3s-environments.md`
- Research: `ai/thoughts/research/01-2026-12-18-disposable-k3s-environments.md`
- Outcome: manage isolated K3s nodes independently, run fixture scenarios against verified installations and retain evidence through cleanup.

## Current State
`README.md` describes separate lifecycle, installation, scenarios and reporting. Only `deploy/k3s/milestone/run.ps1` has Invoke-Kube, a fixed k3d context and live mutations against historical resources. No suite package, tests, build or ignore file exists. Cloud's historical cluster.py at 82ac7d0 demonstrates Docker, internal bridges, in-node kubectl and pause import. Its raw errors and label-wide removal are unsuitable for persistent ownership.

## Desired End State
One Linux CLI supports named and disposable workflows. Inspection shows observed identities and placement. Compatible checks share an installation with independently reset data. Dedicated checks get separate clusters. External targets allow only scoped checks. Each run leaves an honest result and enough state for safe cleanup retry. See AC mapping below.

## Scope
### In scope
- WSL2, local Docker K3s, fixture installation and explicit existing Docker K3s fixture targets, scenario metadata, results, lifecycle tests and documentation.
### Out of scope
- Actual Cloud installation, production management, live network assertions, other test families and archived workflows. Preserve existing ticket edits including 02 and 03.

## Active Project Guardrails
None recorded.

## Impact and Risk Analysis
Privileged nodes require a trusted test daemon. Pin the local socket, avoid host binds, port publication, host kubeconfig and native K3s changes. Never use a display name alone as authority. Interrupted creates, replaced resources and concurrent commands require a durable inventory and serialization. Preserve failed cleanup records. Separate readiness from ownership so broken clusters can still be destroyed safely. Command diagnostics and Kubernetes metadata may contain credentials.

## Implementation Approach
Use Python 3.8 standard library and subprocess argument vectors, matching the available Ubuntu toolchain and prior working lab. Direct Docker supports configurable node counts without installing k3d or exporting credentials. Use a small static scenario list and serial scheduling. A fixture installation is a versioned marker with verifiable identity. Existing installations are explicitly selected by name with trusted expected cluster and installation identities and an immutable Docker server ID. A separate external reference never adopts ownership, even when pointing at a suite-created installation. This bounds the first adapter to Docker K3s while allowing later installer replacement.

## Phase 1: Isolated lifecycle

### Changes
- [x] `suite/__init__.py`, `suite/__main__.py` — expose python3 -m suite with provision, inspect, reset and destroy. Validate names and positive --nodes (default 1). Reject unknown or conflicting targets before mutations.
- [x] `suite/environment.py` — implement Environment and private atomic JSON state under the user's home outside Git, guarded by flock across operations. Journal unique scope, planned resource names and roles before creation, then IDs and cluster/node UIDs as observed. Track partial, healthy, dirty and cleanup pending states. Recover partial creates only by matching planned name, kind and random ownership label. Check recorded IDs and labels before removal by ID, nodes with anonymous volumes before bridge. Treat confirmed absence as success, retain ambiguity/errors for retry.
- [x] `suite/docker.py` — provide bounded docker and kube commands pinned to local daemon and verified server ID. Check tooling, daemon and cached K3s and pause images. Use an internal bridge with Docker-assigned subnet, discovered gateway/default route and server address. Start privileged server then agents with unique hostnames and ephemeral token, no host mounts. Adapt historical flags and pause import per node. Wait for exact expected node set, distinct UIDs and Ready. Inspect cluster UID (kube-system namespace), versions, roles and node identities. Recheck on reuse.
- [x] `tests/__init__.py`, `tests/test_environment.py` — fake Docker/Kubernetes boundary for creation, readiness, isolation, locking and interrupted cleanup.

### Automated verification
- [x] `python3 -m unittest tests.test_environment` — lifecycle, identity and recovery tests pass offline.

### Optional developer checks
- [x] On a designated test daemon compare one and two node inventories and host context before and after destruction.

## Phase 2: Fixture installation, scoped data and orchestration

### Changes
- [x] `suite/fixtures.py` — implement install and verify using a dedicated versioned ConfigMap marker and UID. Allow independent install on clean owned nodes. Expose expected identifiers via inspect. Existing mode requires a trusted server ID, cluster UID and marker UID plus compatible version and healthy nodes before writes. Never install, destroy or perform broad reset through this mode.
- [x] `suite/fixtures.py`, `suite/environment.py` — journal each run/scenario's random data identifiers and ownership before writes. Use create-only ConfigMaps with fresh challenges and exact readback. Launch two pause pods on one node and an additional remote pod for cross-node checks. Verify Ready and actual node assignments, surface observations via inspect (persist last evidence after cleanup). Reset only journaled objects with matching ownership and identity, use UID preconditions for deletion where applicable and verify absence. Fail closed on ambiguity, exclude dirty environments from reuse and permit verified recovery cleanup. Preserve foreign data in the same namespace.
- [x] `suite/runner.py`, `suite/__main__.py` — expose install and run with scenario, group and full selection. Declare dependencies, prerequisites, starting state, minimum nodes and sharing. Resolve prerequisites and dependencies before execution, deduplicate and order them. Include two compatible scenarios, multi-node placement, fresh installation and a dedicated disruptive fixture. Reuse healthy compatible capacity, separate incompatible or disruptive work. Reject disruptive requests on named/shared targets before mutation. Skip fresh assertions explicitly on attachment while satisfying installation prerequisites by verification. Skip blocked dependents and continue independent work safely.
- [x] `tests/test_runner.py` — cover selection, reset, external restrictions, isolation and failure propagation.

### Automated verification
- [x] `python3 -m unittest tests.test_environment tests.test_runner` — verify identities, observed placements, sharing and reset with simulated failures.

### Optional developer checks
- [x] Exercise repeated named and external fixture runs on the same lab.

## Phase 3: Evidence, recovery and operating guide

### Changes
- [x] `suite/report.py`, `suite/runner.py`, `suite/__main__.py` — persist atomic private run JSON from startup, checkpoint before cleanup and finalize after cleanup. Record UTC timestamps, validated environment and version fields, topology, placement, per-step sanitized event logs, pass/fail/skipped/unmet prerequisite and cleanup outcomes. Use controlled fields and reason codes throughout including console errors. Never copy raw subprocess streams, exceptions, secrets or kubeconfigs. Return nonzero for failures, missing requirements or incomplete cleanup.
- [x] `suite/runner.py`, `suite/environment.py` — finally clean disposable resources on success, failure and interrupt unless explicitly retaining failures. Persist identifiers for independent retry by name after abrupt death. Surface partial failures and preserve original results. Keep named installations available after scoped cleanup.
- [x] `README.md`, `.gitignore` — replace planning-only status, document prerequisites, images, capacity estimates, privileges, isolation limits, commands for every AC, report paths, retention and recovery. Exclude generated state, reports, credentials, kubeconfigs and Python caches.
- [x] `tests/test_report.py`, `tests/test_live.py` — validate diagnostics and add explicitly gated disposable Docker demonstrations.

### Automated verification
- [x] `python3 -m unittest discover -v` — offline cases pass, live cases skip by default.
- [x] `python3 -m suite --help` and `git diff --check` — CLI loads and tracked diff is clean.
- [x] `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` — user explicitly authorized WSL2 privileged local Docker verification, pulling required public images if missing and cleaning up only suite-created resources. Run against new disposable resources only. Existing clusters, production and external targets are excluded. Exercise attachment semantics using only a newly created suite lab as the test double.

### Optional developer checks
- [x] None.

## Test Strategy
Use unittest, temporary private homes and command fakes for deterministic failure injection. Separately exercise actual Docker/K3s on an explicitly designated daemon.

## Acceptance-Criteria Traceability
| Ticket AC in order | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| 1 topology and isolation | docker, inspect, placement | environment and live |
| 2 declarations and prerequisites | runner selection | runner dependency tests |
| 3 reset and rerun | scoped challenges | stale readback and live reuse |
| 4 attach | verify and external restrictions | external mutation audit |
| 5 reject unsafe reuse | identity checks and dirty state | replacement and reset failures |
| 6 composed isolation | dedicated allocation and finally | setup failure and full run |
| 7 interruption | journal, retain and retry | partial create and interrupt |
| 8 report | private JSON and controlled logs | canary and status tests |
| 9 operations | README and ignore rules | CLI and ignore checks |

## Risks and Rollback/Recovery
Retry verified scoped cleanup or destroy by recorded identity before removing the runner. Preserve private state until recovery succeeds. On mismatch leave resources untouched and report the conflict. No migration or changes to existing deployments.

## References
Ticket and research above, `README.md`, `deploy/k3s/milestone/run.ps1`, and historical Cloud lab paths recorded in research.
