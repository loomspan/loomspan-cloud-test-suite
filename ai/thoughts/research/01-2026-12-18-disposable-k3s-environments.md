---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: d9855844279e0b162041b0dc861ae7df84441a5a
ticket: ai/thoughts/tickets/01-2026-12-18-disposable-k3s-environments.md
tags: [k3s, wsl2, fixtures, lifecycle]
---

# Disposable and reusable K3s environments research

## Research Question

Which existing components provision or identify test environments, schedule fixtures, isolate test data, recover from interruption and report outcomes?

## Summary

The suite describes a future runner in `README.md:5-27`. The only tracked runner operates on a preconfigured single-node milestone cluster. Cloud history contains a separate two-node Docker lab. Neither provides a reusable scenario lifecycle or a sanitized suite report.

## Repository State

At 2026-12-18T08:36:25-08:00, the only local changes were pre-existing edits to tickets 01, 02 and 03 under `ai/thoughts/tickets/`. This research uses those revisions and leaves them intact. The sibling Cloud checkout was on main at `ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691` with an unrelated edit to `ai/thoughts/future/data-extension.md`. All Cloud inspection was read-only.

## Current Behavior and Data Flow

The archived `deploy/k3s/milestone/run.ps1` has one fixed workflow.

1. Lines 2–52 require explicit kubeconfig and context, compare a fixed k3d context, check the API address is loopback and match exactly one expected node name. The script queries two deployments and waits for certificates. Command failures throw.
2. Lines 54–104 stage build inputs, build and import images, scale both deployments down, wait for engine termination and delete a named job, database deployment and two claims. These are live mutations in fixed namespaces. The old Cloud build tree is absent here (`README.md:29-37`).
3. Lines 106–128 generate a temporary password file, apply a Secret, remove the file in a finally block, deploy PostgreSQL, patch the engine, apply the job and restart the engine.
4. Lines 130–170 read a probe log checkpoint, compare the reported pod UID against the sole live engine pod, scale down and up with replica preconditions and poll job status. The script emits job logs and uses exceptions and deadlines. The UID check concerns a pod, with no persisted environment identity or interrupted cleanup record.

## Key Components

Cloud commit `ad6619c` removed the examples linked by ticket 01 line 32. The following paths are relative to `../loomspan-cloud` at Git revision `82ac7d0653a075da917c0b927920171abf8e7ce5` under `ai/thoughts/research/2026-12-16-outbound-network-protections/k3s/`. They are historical evidence.

- `run.sh:2-11` creates a random scope under /tmp, registers teardown on shell exit and runs a fixed sequence of Python phases with fail-fast shell behavior.
- `cluster.py:5-41` derives two names and a Docker label from the state path, checks that label before executing kubectl inside the server, and retries checks with deadlines. Command errors include excerpts of raw stderr and stdout.
- `cluster.py:50-71` creates a private directory and internal bridge on a fixed subnet, starts privileged server and agent containers with a shared random token, and waits for registration and Ready. It uses local rancher/k3s:v1.37.3-k3s1 with several bundled components disabled, imports pause and JRE images through Docker save and containerd, and prints nodes. No host kubeconfig or published port participates.
- `fixtures.py:14-34,51-53` binds pods via nodeName, waits for pod state and prints wide placement output.
- `cluster.py:43-48,73-87` removes containers by label and networks by label and allowed name. Startup exceptions trigger tail logs and cleanup. The down command repeats cleanup using the same scope. No registry tracks retained, external or dirty environments.

## Affected Areas

| Area | Current behavior and evidence |
| --- | --- |
| Selection and reuse | `README.md:15-25` describes named, fresh and disruptive runs. No tracked scenario declarations, dependency resolver, shared-target policy or scoped reset exist. Ticket 01 lines 20–26 define the required demonstrations. |
| Installation | `ai/thoughts/tickets/02-2026-12-18-cloud-installer-integration.md:11-15` assigns actual installation and verified identity handoff to ticket 02. Current Cloud `docs/runbook-k3s.md:3,9,25,37` assumes existing Linux nodes and named kubectl access with additional platform requirements. |
| Qualification | `ai/thoughts/tickets/03-2026-12-18-outbound-network-qualification.md:11-14` depends on packaged Cloud components and dedicated outage environments. Ticket 01 line 34 excludes real network assertions. |
| Evidence | Ticket 01 lines 16 and 27–28 require sanitized outcomes and cleanup evidence. No tracked report schema, report writer or repository .gitignore exists at the recorded commit. |

## Existing Tests and Fixtures

Git inventory contains the archived manifests, image definitions and PowerShell probe workflow, with no automated lifecycle tests or fixtures for stale data, dependency failures, interrupted cleanup, ownership mismatch or report privacy. The historical lab exercises live nodes and network workloads. Research ran no workloads or service checks.

## Dependencies and Operational Constraints

Ubuntu WSL2 has Python 3.8.10, Docker CLI 29.10.1, native k3s and kubectl on PATH. The user belongs to the docker group and the local socket exists. Neither k3d nor Podman resolved on PATH. Daemon health, cached images, capacity and permission to launch privileged nodes were not tested. The historical lab requires privileged Docker, available bridge space and local images. It passes a node token to Docker and emits diagnostic text directly.

## Historical Context

Suite commit `6f4f192` introduced the milestone. Commit `d985584` records planning for K3s setup. `ai/thoughts/design-lens.md:3-5` lists no active project guardrails.

## Open Questions

The suite has no established representation for an explicit existing fixture target, its independently verified identity or the baseline after reset. The ticket defines the observable guarantees and leaves the interfaces open.
