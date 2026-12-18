# Outbound network qualification implementation plan

## Overview

- Ticket — `ai/thoughts/tickets/03-2026-12-18-outbound-network-qualification.md`
- Research — `ai/thoughts/research/03-2026-12-18-outbound-network-qualification.md`
- Outcome — implement executable checks for all six gates. Distinguish suite acceptance from an open Cloud release decision.

## Current State

`suite/runner.py` dispatches named Cloud workflows under the CLI lock. Its sequential actions stop on error. `suite/local.py:run_local` continues independent steps in an isolated disposable KVM guest. The retained checkout candidate 97b317593bfb96d9cce3ac693f3adca8 and report e4da667f0df5874311c35fe75ccb04bd show preparation, two wget controls and readiness only. `Local.sandbox` cannot distinguish arbitrary wget failure from network denial. `Target.pin/site` checks cluster, nodes, allocation and run. Attach is read-only. Existing `workflow` runs install, fault, worker, maintenance and recovery cases. `Report.finish` ignores skips alone.

## Desired End State

One private report indexes six summaries with links to per-case observations and outstanding conditions. Local execution runs independent available paths while external paths remain blocked. A designated integration run can add installed and external evidence and reuse compatible installer results. See traceability below. Preserve existing command semantics.

## Scope

### In scope

Python suite CLI, local fixtures, designated site action contracts, evaluations, installer reuse, documentation and tests.

### Out of scope

Cloud changes, release approval, free-form network targets, production or existing cluster access. During this pipeline use only controlled doubles, authorized disposable local Docker/KVM environments and public dependencies. No live site or external probes.

## Active Project Guardrails

None recorded.

## Impact and Risk Analysis

An aggregate pass, version match or silent receiver can falsely qualify a path. A late failure can hide an earlier incident. Persist evidence incrementally, validate exact context and stop before another affected request. Operator outputs, exceptions and private configuration can leak credentials. Store only bounded typed fields and fixed reasons. A site lease must cover all mutations including recovery and cleanup.

## Implementation Approach

Use a suite-owned case matrix, scheduler and per-case assertions. Extend the existing trusted site operator for infrastructure-specific observations and bounded actions. Keep decisions, ordering, controls and correlation in Python. A report importer alone cannot execute missing cases. A generic boolean from a site cannot prove the assertions. Use representative equivalent paths as allowed by the Cloud ticket while keeping distinct mechanisms, topologies and lifecycle events separate.

## Phase 1 — Evidence and selection

### Changes

- [x] `suite/qualification.py` — define required cases, dimensions and prerequisites independently of supplied results. Use `candidate.select` or `local.baseline` and full release evidence including source, version, checkout revision and inputs when applicable, bundles, images and artifact pins. Bind observations to run, installed identities, cluster, topology and per-node UID, architecture, execution, kernel, K3s, runtime, families, controller and policy revision. Preserve source links for reused results.
- [x] `suite/qualification.py` — persist through `Report.save` before and after each case. Include inputs, expected/actual, controls and sanitized client, translation and receiver references keyed by unique attempt. Distinguish failure, missing, inconclusive, simulated and real verified coverage. List all gaps from the initial matrix even on interruption. Surface unresolved requirements via nonpassing steps. Prioritize observed private reachability including authentication rejection or receiver-only delivery over failed controls or missing ancillary data. Save an incident with path and observations immediately and halt affected work before cleanup.
- [x] `tests/test_qualification.py` — exercise completeness, provenance, status and incident precedence.

### Automated verification

- [x] `python3 -m unittest tests.test_qualification -v` proves no credit for absent or synthetic results.

### Optional developer checks

None.

## Phase 2 — Execution boundaries and local evidence

### Changes

- [x] `suite/runner.py` — register `cloud qualify` in CLOUD and dispatch from run_cloud through the existing locked CLI. Default to isolated mode with strict local input validation. Keep `cloud local` compatible.
- [x] `suite/local.py` — reuse run_local dependencies, guest provisioning and destruction. Add qualification hooks for fixed owned controls and guarded observations, including local TCP/UDP where fixtures support them, actual guard fingerprint and packaged readiness. Correlate live controls with receiver observations and bound attempts. Exercise independent packaged startup and privilege checks available without installation. Keep local simulated routes, isolated image results and installed observations distinct. Record explicit reasons for unavailable capabilities. Preserve zero site access even with malformed configuration.
- [x] `suite/cloud.py` and `suite/qualification.py` — require explicit integration selection, matching publicControl and dedicated authorization for designated receivers and ingress before their use. Reuse Target pinning, release/health checks and site action transport. Support owned single and multi-node allocations, share healthy setup for compatible checks only. Refuse shared disruption before mutation, verify dedicated purpose, lease, holder and topology, recheck around changes and release only owned resources in finally. Never relax attach or ordinary installer checks.
- [x] `tests/test_local.py`, `tests/test_qualification.py` — test local and controlled dispatch, scope, stale identities, interruptions and cleanup.

### Automated verification

- [x] `python3 -m unittest tests.test_qualification tests.test_local tests.test_cloud -v` proves separation and retained installer behavior.

### Optional developer checks

None.

## Phase 3 — Six gate workflows and reporting

### Changes

- [x] `suite/qualification.py` — implement each row below with explicit action inputs, expected observations and checks. Correlate each stage to its attempt and destination including translation where relevant. Require live positive controls and complete receiver observation windows for denial. Timeouts or dead controls alone are inconclusive. Run sequentially and check for incidents after each observation.
- [x] `suite/cloud.py`, `suite/rehearsal.py` — reuse workflow actions for missing installer cases. Add scoped evidence where existing results lack node, revision, diagnostics or restoration detail. Match private prior reports by run, exact build, relevant conditions, case, successful steps and cleanup. Validate case-specific evidence before skipping. Re-evaluate missing or mismatched cases on compatible authorized allocations, otherwise retain gaps. Do not infer arm64 execution from bundle presence or installer rejection from suite inventory.
- [x] `tests/test_qualification.py`, `tests/test_cloud.py` — controlled integration paths and negative mutations for every row, installer reuse and fallback.
- [x] `README.md`, `CLOUD.md` — document invocation, private inputs, action and observation schemas, fixture authorization, cleanup, interpretation, reuse and outstanding live conditions. Remove stale planned status.

### Automated verification

- [x] `python3 -m unittest discover -v` passes offline. Run disposable checks in the testing plan and inspect persisted reports for scope, gaps and cleanup.

### Optional developer checks

None. Real site evidence remains mandatory for release.

## Test Strategy

Use unittest tables for individual assertions, controlled operator and installer paths through run_cloud, and disposable local guest observations. See the companion testing plan.

## Acceptance-Criteria Traceability

| Acceptance criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| 1 Private isolation | Compare guarded and control TCP/UDP at owned fixtures for engine IP, backend, same/remote workloads, Services and endpoints, hosting/remote nodes and aliases, API, private routes, metadata fixture, storage and direct NFS. Include IPv6 and mapped forms. | Missing control, auth rejection, delivered UDP, topology and family gaps |
| 2 Public | Approved DNS real answers and receiver-confirmed unique IPv4 exchanges outside TCP 80/443 and UDP 53 with unchanged policy | Wrong resolver, ports, nonce, simulated route |
| 3 Platform | Backend mTLS replies, real Traefik, wrong callers/ports, backend outage loopback snapshot and identity limits, publication/invocation, Longhorn trace continuity across remount and node change, NFS denial, retention CronJob lineage and outcome, blocked loopback HTTPS callback, paired extension/external HTTPS authorization for valid/absent/insufficient credentials including shared node IP | Wrong identity, missing storage transition, unrelated job, mismatched decisions |
| 4 Enforcement | Configuration, variables, skills and model selections across literals, redirects and changing DNS with translated destination. Bind enabled-client inventory to credential isolation and initialization evidence. Check newly vetted extension and unchanged policy/code. | Missing client, stale link, mismatched final destination |
| 5 Startup | Missing runtime/helper/rules, invalid rules and stale marker each require expected failure stage and observed Java absence. Check quiet initialization, validation, publication and restoration. Verify first protected invocation at startup, replacement, reschedule, node restart and cluster recovery under both controller states. | Wrong fault, late first attempt, unchanged placement, traffic or incomplete observation |
| 6 Operability | Every eligible node and both architectures, verified runtime/rules and private/NFS/DNS/public preflight, local hostname, fresh/reconcile without rollout, failed operations with node/path and preserved revision, update/rollback, worker admission, replacement recovery, effective restricted privileges, actual installer IPv6-only and dual-stack rejection | Partial node coverage, stale reuse, missing workflow execution, incorrect rejection origin |
| Evidence and safety | Phases 1–3 enforce identity, scope, summaries, reuse and incident stop | Serialization, refusal before side effect, partial reports and cleanup tests |

## Risks and Rollback/Recovery

Preserve earlier reports and retained candidate. On interrupted or failed cleanup report the allocation and follow existing scoped recovery procedures. Never reuse uncertain state. Revert suite additions without altering Cloud or existing installations.

## References

Ticket and research above, `CLOUD.md`, `suite/{runner,report,candidate,local,cloud,rehearsal,smoke}.py`, sibling Cloud ticket at commit `82ac7d0`.

## Implementation notes

The command uses the existing private CLI and site process. The operator owns
the authorized fixtures and returns measurements for a single suite-selected
probe at a time. Healthy slots use an already installed dedicated allocation
with the install identity verified through Target. Each disruptive slot needs
a distinct lease. Family rejection uses a subordinate disposable fixture
under that lease so the pinned management cluster stays available for checks
and cleanup. Installer workflows still require separate clean allocations.
See CLOUD.md for the schema, slot names, matching conditions and recovery.

The guest's BusyBox control did not provide the required UDP observations.
A small standard-library Go fixture now compiles offline and runs inside
unprivileged guest pods. TCP timed out on the selected guard. Accept this
as isolated evidence only with both independently echoed challenges, an
uninterrupted receiver and exact receiver logs across the entire window.
The installed contract requires an additional correlated drop observation
for timeouts. No external network testing or release decision is implied.
