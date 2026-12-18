# 02 — Cloud installer integration

**Status** — Planned. Depends on [the environment lifecycle and runner](01-2026-12-18-disposable-k3s-environments.md).

## Outcome

Verify a real Cloud installation from a selected release. A successful installation is both a recorded test result and the starting point for compatible scenarios, including [outbound network qualification](03-2026-12-18-outbound-network-qualification.md).

## Scope

- Follow the [Cloud K3s runbook](https://github.com/loomspan/loomspan-cloud/blob/main/docs/runbook-k3s.md) for the release under test. Record installer bundle checksums, node tool revisions, image digests and platform versions. Use distributed artifacts and supported operator workflows. Keep production code and release fixes in Cloud.
- Provision or verify the required infrastructure, including Flannel, DNS, Traefik, certificates, encrypted Longhorn storage, designated Auth and PostgreSQL dependencies, and reachable network controls. Identify missing prerequisites before dependent tests. Keep test credentials out of reports.
- Exercise administrator node preparation separately from the kubectl installer. Test Check, Prepare, Initialize, Reconcile and Recover with the same protection on local and public installations.
- Offer a fresh install as a standalone test or a setup step with its own result. Return a verified environment identity and non-secret connection details to the runner. When reusing an installation, verify compatibility and health and mark fresh installation as skipped.

## Acceptance criteria

- [ ] Install on a fresh single-node cluster. Verify read-only Check, retryable preparation, guarded engine startup, backend readiness, mounted storage and a deterministic publish/invoke smoke test. A local-only hostname works without disabling protection.
- [ ] Run a second compatible scenario on the same installation. Confirm unchanged Reconcile preserves the engine pod identity and published application.
- [ ] Demonstrate a failed or inconclusive preflight before prompting, durable writes, draining or routing changes on Initialize, Reconcile and Recover. Identify the node and failed path. Confirm the previous working deployment remains usable where present.
- [ ] In dedicated environments exercise interrupted setup, template conflicts, safe retry, new worker quarantine and promotion, engine replacement and restoration of a confirmed publication.
- [ ] Rehearse a K3s upgrade, incompatible guard revision, mixed-revision rejection and planned rollback with matching protected artifacts. Verify no fallback to an unguarded engine. Record architecture-specific evidence for Linux amd64 and arm64, identifying emulation separately.
- [ ] Use the existing Cloud recovery procedure on a disposable replacement cluster. Verify local network preparation before serving, restored data and the expected invocation result. Preserve recovery evidence for Gate 6.
- [ ] Report which checks ran, their controls and outcomes, and any remaining gaps. Preserve diagnostics before cleanup. Document targeted and composed runs.

## Boundaries

Use dedicated resources for destructive cases. Leave shared development installations intact. Installer preflight checks independent public connectivity. Public callbacks to the installation itself are a separate release test.
