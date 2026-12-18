# 01 — Disposable K3s environments and scenario runner

**Status** — Planned. No dependency on another suite ticket.

## Outcome

A developer can keep a named environment for repeated tests or run a group from a clean start with automatic cleanup. Start with Linux under WSL2 and disposable K3s nodes. Keep the environment lifecycle reusable by scenarios beyond networking.

## Scope

- Provide independent provisioning, inspection, reset and destruction. Let the runner compose those operations with installation and scenario execution. [Ticket 02](02-2026-12-18-cloud-installer-integration.md) supplies the actual Cloud installation step.
- Default to one node. Use the same provisioning path with a configurable node count. Demonstrate a server and a worker with distinct identities and observable placement.
- Let a scenario declare the required starting state, node count, dependencies and whether it can share an installation. Support targeted, grouped and full runs. Use a minimal fixture to exercise orchestration before Cloud is available.
- Distinguish suite-created resources from explicitly selected existing test installations. Verify identity and health before reuse. Scope data to a run and scenario. Reset only owned test data. Retire a dirty environment when a safe baseline cannot be established.
- Adapt the [Cloud K3s research fixtures](https://github.com/loomspan/loomspan-cloud/tree/main/ai/thoughts/research/2026-12-16-outbound-network-protections/k3s) selectively. Document prerequisites, privileged operations and resource needs. Keep cluster access and node changes isolated from the native WSL2 installation.
- Record scenario outcomes, environment identity, versions, node topology, timestamps, relevant logs and cleanup status in a sanitized local report outside version control. Distinguish failures, skipped checks and unmet prerequisites from passes.

## Acceptance criteria

- [ ] Create, inspect and destroy both a single-node and a two-node environment. Verify same-node and cross-node placement. Neither operation changes the host's default Kubernetes context or existing installations.
- [ ] Run two compatible fixture scenarios on one environment, reset their data and rerun one independently without recreating the cluster. Demonstrate that stale data cannot make the second run pass.
- [ ] Attach to a named existing test installation without provisioning or reinstalling. Skip fresh-install assertions and reject destructive scenarios on a shared target.
- [ ] A composed run isolates a disruptive scenario, skips dependent tests on setup failure, captures evidence and cleans up its own disposable resources on success or failure.
- [ ] Interrupt a run and demonstrate safe cleanup by identity on retry. Preserve unrelated resources and surface cleanup failures. Document how to retain a failing disposable environment for inspection.
- [ ] Document the supported lifecycle and demonstrate that credentials, kubeconfigs and generated reports stay out of tracked files.

## Boundaries

Keep the first runner small. Cloud installation, real network assertions, production environment management and additional test families are outside this ticket.
