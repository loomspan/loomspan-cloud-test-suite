# 02 — Verify a Cloud release and reuse the installed environment

**Status** — Planned. Depends on [the environment lifecycle and runner](01-2026-12-18-disposable-k3s-environments.md).

## Outcome

Verify a real Cloud installation from either a checkout built before publication or a pinned published version used as a stable baseline for other changes such as extensions. A successful installation is both a recorded test result and the starting point for compatible scenarios, including [outbound network qualification](03-2026-12-18-outbound-network-qualification.md).

## Requirements

- Default local testing to no external test traffic. Run independent checks and report the public prerequisite as blocked, with dependent installation steps skipped. Give a designated integration environment an explicit opt-in for a configured, authorized public control hostname. Keep the installer's real preflight mandatory for successful installation and release qualification.

- Support concurrent development on the same machine. Use a disposable Linux guest for operations requiring isolated kernel, storage or service state. Bound CPU, memory and disk usage, check capacity first and fail clearly when unavailable. Keep networking, hostnames, credentials, storage and test data separate from any running development installation.

- Provision a disposable Cloud environment automatically from the selected build using the suite lifecycle. Set up every locally supportable prerequisite, including infrastructure and test data, and supply the local integration in this repository. Do not require a preallocated site or a developer-written operator for local work. Keep genuinely external inputs configurable and identify precisely what the developer must supply. Preserve the supported Cloud protections and distinguish local simulation from real release evidence.

- Build the current Cloud source locally for this development run. Use Cloud's supported build and packaging workflows. Record the source revision, any build-input changes, installer bundle checksums, node tool revisions, image digests and platform versions. Follow the candidate's [Cloud K3s runbook](https://github.com/loomspan/loomspan-cloud/blob/main/docs/runbook-k3s.md). Keep production code and release fixes in Cloud.
- Select the Cloud source explicitly per run. A checkout build requires no published release. Published mode uses a pinned version and authenticated artifacts without rebuilding Cloud. Both modes use the same downstream checks. Preserve the selected Cloud identity across installation, reuse and qualification. Keep rollback and separately tested components distinct from the Cloud build.
- Provision or verify the required infrastructure, including Flannel, DNS, Traefik, certificates, encrypted Longhorn storage, designated Auth and PostgreSQL dependencies, and reachable network controls. Identify missing prerequisites before dependent tests. Keep test credentials out of reports.
- Exercise administrator node preparation separately from the kubectl installer. Test Check, Prepare, Initialize, Reconcile and Recover with the same protection on local and public installations.
- Offer a fresh install as a standalone test or a setup step with its own result. Return a verified environment identity and non-secret connection details to the runner. When reusing an installation, verify compatibility and health and mark fresh installation as skipped.
- Keep Cloud V1 at one backend and one execution engine regardless of K3s node count. Use dedicated resources for destructive cases. Leave shared development installations intact.

## Acceptance criteria

For this ticket's implementation and local commit, the developer requires every check below to be implemented, all available local checks to pass, integration paths to be tested with controlled inputs, and a clean independent automated review. An unavailable live dependency can block execution of an implemented check. Report each such gap as a Cloud release blocker. Only real successful live evidence can qualify installation, recovery and the other release criteria. No missing implementation, failed local test or simulated result qualifies for a waiver.

- [ ] Standalone and composed runs report installation separately and identify source mode, version, checkout revision and build inputs when built locally, installer bundle checksums, node tool revisions, image digests and platform versions. Reports and retained diagnostics exclude test credentials.
- [ ] Missing infrastructure prerequisites are named and dependent checks are skipped. Results distinguish administrator node preparation from kubectl installer operations.
- [ ] The runner receives verified environment identity and non-secret connection details after installation or successful attachment. Attaching to a healthy, compatible installation skips fresh installation. Unhealthy or incompatible targets are rejected without modification.
- [ ] Install on a fresh single-node cluster. Verify read-only Check, retryable preparation, guarded engine startup, backend readiness, mounted storage and a deterministic publish/invoke smoke test. A local-only hostname works without disabling protection.
- [ ] Run a second compatible scenario on the same installation. Confirm unchanged Reconcile preserves the engine pod identity and published application.
- [ ] Demonstrate a failed or inconclusive preflight before prompting, durable writes, draining or routing changes on Initialize, Reconcile and Recover. Identify the node and failed path. Confirm the previous working deployment remains usable where present.
- [ ] Destructive cases run only on dedicated environments. Exercise interrupted setup, template conflicts, safe retry, new worker quarantine and promotion, engine replacement and restoration of a confirmed publication. Adding a worker leaves one backend and one execution engine.
- [ ] Local and public installations enforce the same protection during Check, Prepare, Initialize, Reconcile and Recover. Preflight verifies independent public connectivity without requiring a public callback to the installation.
- [ ] Rehearse a K3s upgrade, incompatible guard revision, mixed-revision rejection and planned rollback with matching protected artifacts. Verify no fallback to an unguarded engine. Record architecture-specific evidence for Linux amd64 and arm64, identifying emulation separately.
- [ ] Use the existing Cloud recovery procedure on a disposable replacement cluster. Verify local network preparation before serving, restored data and the expected invocation result. Preserve recovery evidence for Gate 6.
- [ ] Report which checks ran, their controls and outcomes, and any remaining gaps. Preserve diagnostics before cleanup. Document targeted and composed runs.
- [ ] A candidate built from the current Cloud checkout can enter verification without publishing. A pinned published version can enter the same checks without a source checkout. Missing or conflicting inputs never silently switch modes.
- [ ] From a clean start the documented command creates a suite-owned environment, provisions and verifies local dependencies, and proceeds to the installer when ready. Reports identify provisioned services, remaining prerequisites and how to configure them. A blocked run preserves diagnostics and cleans up owned resources without touching unrelated installations.
- [ ] Demonstrate coexistence with a development instance using isolated fixtures. Setup, use and teardown leave existing Kubernetes contexts, host services, disks, DNS, listening ports and developer data unchanged. Insufficient capacity or unavailable isolation prevents unsafe provisioning.
- [ ] Default local runs make no external test requests, show the missing public control and never claim full installation or qualification. An opted-in integration run requires a valid designated hostname and records actual preflight outcomes. Failed or inconclusive controls block dependent steps in either mode.

## Context

The developer authorized a local disposable KVM guest inside Docker using /dev/kvm, a verified public guest image and temporary virtual disks. Keep the developer's actual Cloud installation out of scope. Use no host block devices or changes to host services.

The developer requested automatic provisioning in Ticket 02 after the initial site-based implementation. Consult the earlier Cloud research for reusable setup techniques and check what it actually exercised. Use the retained checkout candidate for local verification when it matches the selected source.

The developer confirmed Cloud has no published releases yet. Use the checkout mode now. Future runs can also use published Cloud as a baseline for testing other components. Implementing extension scenarios is outside this ticket. Local verification remains limited to disposable K3s resources in WSL2, with privileged Docker and required public image pulls authorized. Existing clusters, production and external test targets are excluded.

Public callbacks to the installation itself are a separate release test.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Privileged node preparation, external dependencies and recovery across releases require planning and independent review of failure behavior.
- **Reassessment triggers:** Reassess if existing integration coverage already verifies these workflows and only bounded reporting changes remain.
