# 01 — Run scenarios on disposable or reusable K3s environments

**Status** — Planned. No dependency on another suite ticket.

## Outcome

A developer can keep a named environment for repeated tests or run a group from a clean start with automatic cleanup. Start with Linux under WSL2 and disposable K3s nodes. Keep the environment lifecycle reusable by scenarios beyond networking.

## Requirements

- Provide independent provisioning, inspection, reset and destruction. Let the runner compose those operations with installation and scenario execution. [Ticket 02](02-2026-12-18-cloud-installer-integration.md) supplies the actual Cloud installation step.
- Default to one node. Use the same provisioning path with a configurable node count. Demonstrate a server and a worker with distinct identities and observable placement.
- Let a scenario declare the required starting state, node count, dependencies and whether it can share an installation. Support targeted, grouped and full runs. Use a minimal fixture to exercise orchestration before Cloud is available.
- Distinguish suite-created resources from explicitly selected existing test installations. Verify identity and health before reuse. Scope data to a run and scenario. Reset only owned test data. Retire a dirty environment when a safe baseline cannot be established.
- Document prerequisites, privileged operations and resource needs. Keep cluster access and node changes isolated from the native WSL2 installation.
- Record scenario outcomes, environment identity, versions, node topology, timestamps, relevant logs and cleanup status in a sanitized local report outside version control. Distinguish failures, skipped checks and unmet prerequisites from passes.

## Acceptance criteria

- [ ] Provisioning defaults to one node. Requesting two nodes through the same workflow yields a server and worker with distinct identities. Inspection confirms same-node and cross-node placement. Creation, inspection, reset and destruction leave the host's default Kubernetes context and unrelated installations unchanged.
- [ ] Targeted, grouped and full fixture runs honor declared starting state, node count, dependencies and sharing constraints. A missing prerequisite is identified before dependent scenarios run.
- [ ] Run two compatible fixture scenarios on one environment, reset their data and rerun one independently without recreating the cluster. Demonstrate that stale data cannot make the second run pass.
- [ ] Attach to a named existing test installation without provisioning or reinstalling. Skip fresh-install assertions and reject destructive scenarios on a shared target.
- [ ] Reject reuse when identity or health checks fail. If reset cannot establish a safe baseline, exclude the environment from further runs. Preserve externally owned installations and data outside the scenario's scope.
- [ ] A composed run isolates a disruptive scenario, skips dependent tests on setup failure, captures evidence and cleans up its own disposable resources on success or failure.
- [ ] Interrupt a run and demonstrate safe cleanup by identity on retry. Preserve unrelated resources and surface cleanup failures. Document how to retain a failing disposable environment for inspection.
- [ ] The local report records environment identity, versions, topology, timestamps, relevant sanitized logs and cleanup status. It distinguishes passes, failures, skips and unmet prerequisites for each scenario. Reports contain no credentials or kubeconfigs.
- [ ] Lifecycle documentation covers prerequisites, privileges and resource needs. Credentials, kubeconfigs and generated reports stay out of tracked files.

## Context

The [Cloud K3s research fixtures](https://github.com/loomspan/loomspan-cloud/tree/main/ai/thoughts/research/2026-12-16-outbound-network-protections/k3s) are examples to adapt selectively.

Keep the first runner small. Cloud installation, real network assertions, production environment management and additional test families are outside this ticket.

For this pipeline run the developer authorized local disposable K3s verification in WSL2 with privileged Docker containers and required public image pulls. Clean up only suite-created resources. Use disposable fixtures to exercise attachment. Existing clusters, production and external test targets are excluded.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** The runner must coordinate resource ownership, reuse and cleanup across shared and disposable environments, including interrupted runs.
- **Reassessment triggers:** Reassess if an existing runner already enforces these lifecycle guarantees and only bounded fixture work remains.
