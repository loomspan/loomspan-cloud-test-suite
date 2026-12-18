# 03 — Qualify outbound network protection against six Cloud release gates

**Status** — Planned. Depends on [environment management](01-2026-12-18-disposable-k3s-environments.md) and [installer integration](02-2026-12-18-cloud-installer-integration.md).

## Outcome

Collect repeatable evidence against the six gates in the [Cloud outbound network ticket](https://github.com/loomspan/loomspan-cloud/blob/main/ai/thoughts/tickets/2026-12-16-outbound-network-protections.md). That ticket governs release decisions. Keep it open until sufficient evidence exists for every gate.

## Requirements

- Inherit Ticket 02's explicit opt-in for external testing. Local runs must keep external checks blocked and list their evidence gaps while exercising independent paths. Only a designated integration environment with authorized receivers can satisfy those checks.

- Qualify the exact Cloud build selected in Ticket 02, whether a checkout candidate or a pinned published baseline. Carry its source mode, version, checkout revision when applicable and artifact identities into the evidence.

- Use the packaged guard, installer, engine and policies from the same build. Base qualification on observations of the installed release. Prototype rules and simulated installer results cannot establish release behavior.
- Start with disposable single-node and multi-node K3s on WSL2. Share healthy installations for compatible checks. Use authorized dedicated environments for controller outages, restarts, bad runtime configurations and recovery.
- Use designated external receivers and public ingress where required. A simulated Internet fixture only establishes local routing behavior.
- Produce a summary for each gate linking evidence and outstanding checks. Reuse matching installer evidence and run the remaining cases. Stop affected testing and report any customer-reachable private path.

## Acceptance criteria

For this ticket's implementation and local commit, the developer requires all six groups of checks to be implemented, all available local checks to pass, integration paths to be tested with controlled inputs, the reporting and safety criteria below to be demonstrated and a clean independent automated review. A missing prerequisite can block execution of an implemented check. An unimplemented check remains unfinished suite work. Report unverified live checks as Cloud release blockers. Only real successful evidence can satisfy release requirements.

### Checks by gate

- [ ] **1. Private isolation.** Compare guarded TCP and UDP attempts with reachable controls for the engine pod IP, backend, same-node and remote workloads, Services and endpoints, nodes and aliases, Kubernetes API, private routes, metadata fixtures, storage and direct NFS. Verify IPv6 and mapped addresses cannot bypass IPv4-only protection. Distinguish denial from authentication failure or a dead receiver.
- [ ] **2. Public connectivity.** Resolve real names through approved DNS. Exchange identifiable data with authorized public IPv4 receivers over TCP outside HTTP/HTTPS and UDP outside DNS. Confirm data at the receiver without provider-specific policy changes.
- [ ] **3. Platform behavior.** Verify authorized backend mTLS, real Traefik routing, wrong-caller denial, authenticated loopback readiness during backend downtime, and readiness identity limits. Exercise publication, invocation, Longhorn remounts and node changes, direct NFS denial and the real retention CronJob. Compare extension and external client calls through public HTTPS ingress using valid, absent and insufficient credentials, including ingress sharing a node address. Verify local loopback HTTPS callbacks stay blocked.
- [ ] **4. Consistent enforcement.** Exercise representative configuration, variables, skills and model-selected targets with literals, redirects and changing DNS. Observe translated destinations. Verify a newly vetted extension inherits protection unchanged. Link credential and initialization evidence for each enabled client.
- [ ] **5. Startup and recovery.** Prove missing runtime selection, missing helper, invalid or missing rules and stale fingerprints stop Java. Verify no customer-directed initialization traffic. Check the first invocation after startup and restoration through replacement, rescheduling, node restart and cluster recovery with the policy controller available and unavailable.
- [ ] **6. Operability.** Reuse matching [installer evidence](02-2026-12-18-cloud-installer-integration.md) for every eligible node, both supported architectures, normal and failed workflows, upgrade, rollback, new worker admission and replacement-cluster recovery. Verify restricted engine privileges and IPv6-only or dual-stack cluster rejection. Run only missing cases.

### Evidence and safety

- [ ] Single-node and multi-node runs identify the installed build, source mode, checkout revision when applicable, artifact identities and topology. Reject evidence for a different build even when the version matches. Disruptive checks refuse shared targets and run only in authorized dedicated environments.
- [ ] Each executed check records the build, topology, node architecture, kernel and runtime versions, IP families, controller state, inputs, expected and observed results, positive controls and sanitized receiver evidence. Network observations link client, translation and destination evidence wherever those stages participate.
- [ ] Each gate summary links its evidence and lists outstanding checks. Missing, inconclusive and simulated coverage is labeled separately and cannot count as a pass for an unverified path. Local results count only for paths actually exercised.
- [ ] Gate 6 links existing results for the same build and relevant environment conditions. Covered cases are skipped without losing their evidence. Missing or mismatched cases run when prerequisites are available and remain listed as gaps otherwise.
- [ ] Detection of a customer-reachable private path stops affected testing immediately and produces a failure report identifying the path and supporting observations.

## Context

The [Cloud research techniques](https://github.com/loomspan/loomspan-cloud/blob/main/ai/thoughts/research/2026-12-16-outbound-network-protections.md) offer examples for controlled receivers and fault injection. Completing this suite ticket leaves the Cloud release decision with the linked Cloud ticket. Every gate still requires sufficient evidence, including real external observations for public paths.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** The suite evaluates security boundaries under faults and supplies release evidence across multiple environments. A false pass could conceal an exposed private path.
- **Reassessment triggers:** Reassess if the six gates and safety controls are already covered and only presentation of existing results changes.
