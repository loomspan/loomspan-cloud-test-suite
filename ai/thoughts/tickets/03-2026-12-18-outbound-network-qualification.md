# 03 — Outbound network protection qualification

**Status** — Planned. Depends on [environment management](01-2026-12-18-disposable-k3s-environments.md) and [installer integration](02-2026-12-18-cloud-installer-integration.md).

## Outcome

Collect repeatable evidence against the six gates in the [Cloud outbound network ticket](https://github.com/loomspan/loomspan-cloud/blob/main/ai/thoughts/tickets/2026-12-16-outbound-network-protections.md). That ticket governs release decisions. Keep it open until sufficient evidence exists for every gate.

## Approach

Use the packaged guard, installer, engine and policies from the same build. Reuse [research techniques](https://github.com/loomspan/loomspan-cloud/blob/main/ai/thoughts/research/2026-12-16-outbound-network-protections.md) for controlled receivers and fault injection. Replace prototype rules and simulated installer results with observations of the installed release.

Start with disposable single-node and multi-node K3s on WSL2. Share healthy installations for compatible checks. Use authorized dedicated environments for controller outages, restarts, bad runtime configurations and recovery. Use designated external receivers and public ingress where required. A simulated Internet fixture only establishes local routing behavior.

## Acceptance criteria by gate

- [ ] **1. Private isolation.** Compare guarded TCP and UDP attempts with reachable controls for the engine pod IP, backend, same-node and remote workloads, Services and endpoints, nodes and aliases, Kubernetes API, private routes, metadata fixtures, storage and direct NFS. Verify IPv6 and mapped addresses cannot bypass IPv4-only protection. Distinguish denial from authentication failure or a dead receiver.
- [ ] **2. Public connectivity.** Resolve real names through approved DNS. Exchange identifiable data with authorized public IPv4 receivers over TCP outside HTTP/HTTPS and UDP outside DNS. Confirm data at the receiver without provider-specific policy changes.
- [ ] **3. Platform behavior.** Verify authorized backend mTLS, real Traefik routing, wrong-caller denial, authenticated loopback readiness during backend downtime, and readiness identity limits. Exercise publication, invocation, Longhorn remounts and node changes, direct NFS denial and the real retention CronJob. Compare extension and external client calls through public HTTPS ingress using valid, absent and insufficient credentials, including ingress sharing a node address. Verify local loopback HTTPS callbacks stay blocked.
- [ ] **4. Consistent enforcement.** Exercise representative configuration, variables, skills and model-selected targets with literals, redirects and changing DNS. Observe translated destinations. Verify a newly vetted extension inherits protection unchanged. Link credential and initialization evidence for each enabled client.
- [ ] **5. Startup and recovery.** Prove missing runtime selection, missing helper, invalid or missing rules and stale fingerprints stop Java. Verify no customer-directed initialization traffic. Check the first invocation after startup and restoration through replacement, rescheduling, node restart and cluster recovery with the policy controller available and unavailable.
- [ ] **6. Operability.** Reuse matching [installer evidence](02-2026-12-18-cloud-installer-integration.md) for every eligible node, both supported architectures, normal and failed workflows, upgrade, rollback, new worker admission and replacement-cluster recovery. Verify restricted engine privileges and IPv6-only or dual-stack cluster rejection. Run only missing cases.

## Evidence and completion

Record the build, topology, node architecture, kernel and runtime versions, IP families, controller state, scenario inputs, expected result, observed result, positive controls and sanitized receiver evidence. Correlate observations across client, translation and destination where applicable.

Produce a per-gate summary with links to evidence and outstanding checks. Count local evidence for the paths actually exercised. Mark missing, inconclusive or simulated coverage explicitly. Stop affected testing and report any customer-reachable private path. A successful local run alone cannot close unexercised release requirements.
