# Cloud installer integration implementation plan

## Overview
- Ticket: `ai/thoughts/tickets/02-2026-12-18-cloud-installer-integration.md`
- Research: `ai/thoughts/research/02-2026-12-18-cloud-installer-integration.md`
- Outcome: Run a locally built Cloud candidate or a selected pinned published version through the supported installation and maintenance paths. Return verified identity and a safe HTTPS endpoint for reuse, with independent installation and scenario results.

## Current State
`suite/__main__.py:main` locks commands. `suite/runner.py:execute` uses fixture markers and Docker ownership journals. `suite/environment.py:Environment.provision` disables DNS and ingress and uses an internal bridge. `suite/docker.py:kube` targets only the container server. `suite/report.py:Report.finish` fails unmet, failed, unfinished or retained work. None establish release readiness. Cloud's Check can leave controls unverified and Prepare only configures namespaces and RuntimeClass. Live verification belongs to verify-nodes and the deployment operations.

## Desired End State
Standalone fresh, composed reuse, compatible attachment and dedicated rehearsals share real release checks. Each observation identifies its target and release. Missing inputs block dependent steps. Existing fixture commands and defaults remain unchanged. See traceability below.

## Scope
### In scope
- Explicit configured Cloud runs, supported release tools, administrator and installer separation, live observations, negative cases, maintenance, replacement and evidence.
### Out of scope
- Cloud fixes, archived milestone deployment, public callbacks and ticket 03 qualification. Preserve both pending ticket edits. No commits or sync.

## Active Project Guardrails
None recorded.

## Impact and Risk Analysis
Node administration is privileged. A context name or a disposable flag alone cannot establish ownership. Pin the cluster and candidate UIDs, require exclusive dedicated allocations for disruptive work, reject aliases, stale or unexpected topology and recheck before mutations. Separate read-only attachment from fresh and dedicated authority. Never inherit ambient targets. Keep credentials, tool streams, kubeconfigs, private routes, arbitrary metadata and raw exceptions outside retained evidence. Restrict private inputs and subprocesses to trusted operators. Current execution authorization covers only locally created disposable Docker K3s with privileged containers and public image pulls. No existing clusters, production, secrets or external test endpoints. The checkout is selected for development verification. No designated Cloud installation infrastructure was supplied.

## Implementation Approach
Use an opt-in Cloud command under the runner lock and Report, with its own installation dependency and scenario selection. Choose verification of designated Linux K3s infrastructure over changing the isolated Docker fixture. Use a private explicit configuration, named context and pinned target per allocation. Invoke the verified bundle directly. For site-specific actions (node administration, protected inputs, backup, faults and infrastructure lifecycle), support operator checkpoints or narrowly defined trusted site integrations with documented commands and observable postconditions. Keep sequencing, actual release calls, comparisons and pass decisions in the suite. A supplied success flag, offline transcript or executable returning a verdict cannot establish installation. Never map unobservable checks to success.

## Source selection (AC1 and AC12)

Use cloud build on a trusted checkout to create a fresh immutable selection
by run ID. Snapshot the working build inputs and preserve a separate Git
history for Cloud's own tests. Record the source commit, modification flag
and content hash. Run Cloud's pinned source build, workload-images with a
disposable local loopback registry, and installer-bundles. Bind the output
receipt and archives to a successful report before allowing checkout mode
to enter downstream verification. Published mode uses only its pinned
version and authenticated bundles. Reject mixed or absent selectors. Keep
the maintenance upgrade selection separate from the original baseline.
A later component under test must not replace the Cloud identity.

## Phase 1: Release and target preflight
### Changes
- [x] `suite/__main__.py`, `suite/runner.py` — add explicit Cloud selection and standalone installation through the same reporting path. Persist planned blocked steps before work. Reject destructive reuse and invalid combinations before access.
- [x] `suite/release.py` — validate selected Linux host and per-node architecture archives against independent SHA256 pins and sidecars before use. Reject unsafe members, links, duplicates and mismatches. Bind private extracted executable, --version, guard sidecar, workload-images.json schema, version and backend/engine digest references to the same release.
- [x] `suite/cloud.py` — implement explicit kubectl target and bounded process handling, inventory UIDs, versions, architecture and emulation provenance. Check IPv4, Flannel, ServiceCIDR, runtime, enforcement, DNS, Traefik/CRD, issuer, Longhorn CSI, encryption and NFS capabilities, designated Auth and migrated Postgres, image access and authorized network controls. Stage checks by availability. Name missing prerequisites individually. Fail closed on ambiguous target or invalid data.
- [x] `tests/test_cloud.py` — red CLI case, artifact integrity, stale target, missing controls and safe evidence.
### Automated verification
- [x] `python3 -m unittest tests.test_cloud -v` — invalid inputs never reach privileged operations and blocked steps cannot produce green runs.
### Optional developer checks
- None.

## Phase 2: Installation and reuse
### Changes
- [x] `suite/cloud.py` — verify clean single-node allocation. Prepare quarantined nodes with matching guard and private profile, record revision separately from binary digest, restart K3s and inspect handler. Run prepare, check with read-only comparison, verify-nodes, recheck UID before exact label promotion and provision operator inputs. Use the same protection for local and public names including independent HTTPS HEAD, DNS, private TCP and NFS controls. Handle hidden prompts through protected terminal input. Run initialize with documented flags.
- [x] `suite/cloud.py`, `suite/runner.py` — return installation identity only after validating live deployment and pod counts, readiness, guarded RuntimeClass, placement and revision, image references and actual image IDs, certificates, encrypted bound claims and mounts. Bind HTTPS origin, cluster, nodes and installation UIDs to the release. On attachment reobserve compatibility and health without writing, mark fresh skipped only on success. Keep named shared installations intact.
- [x] `suite/smoke.py` — use supported authenticated HTTPS APIs with certificate validation and designated deterministic pack. Stage, validate, publish exact revision, await serving, invoke and compare result. Run a second compatible scenario on the same identity. On suite-owned installation compare engine UID and publication before and after unchanged reconcile and reinvoke. Keep shared attachment observations read-only.
- [x] `tests/test_cloud.py` — exercise ordering, identity, drift, smoke mismatch and redaction.
### Automated verification
- [x] `python3 -m unittest tests.test_cloud tests.test_runner tests.test_report -v` — setup, reuse, failure and reporting invariants hold.
### Optional developer checks
- None.

## Phase 3: Dedicated rehearsals and evidence
### Changes
- [x] `suite/rehearsal.py` — allocate separate dedicated starts for Initialize, Reconcile and Recover faults. Establish healthy controls first, induce a scoped failed or inconclusive path and require the corresponding node and path diagnostic. Observe prompt attempts, durable writes, drain and routing throughout via scoped audit or watches and before/after identity. Distinguish ephemeral probes. Restore controls in finally and verify prior service where present.
- [x] `suite/rehearsal.py` — interrupt setup, test conflicting template preservation and safe retry. Verify new worker quarantine before preparation and promotion, singleton counts, changed engine UID after replacement and confirmed publication restoration. For upgrade and incompatible revision remove eligibility, stop affected service, assert mixed rejection and no unguarded start, preserve policy UID on in-place updates, repeat preparation and verification, recreate sandbox and roll back matching bundle, policy, profile, probe and image. Compare live versions, placement and invocation at each stable state.
- [x] `suite/rehearsal.py` — quiesce source writers, pair Postgres and encrypted shared/history backups including sidecars and protected key, restore detached volumes on a distinct dedicated replacement, repeat local inventory and promotion before serving. Use recover with both handles, original passphrase and fresh secrets. Verify fresh credentials by identity, restored publication, history, trace and invocation. Preserve Gate 6 evidence.
- [x] `suite/runner.py`, `suite/report.py` — persist typed allowlisted observations before cleanup, controls and gaps by operation, local/public and native/emulated architecture. Save failure and cleanup outcomes independently, including interruption and retained resources. Preserve shared targets and require ownership checks on cleanup.
- [x] `tests/test_cloud.py`, `README.md` — cover adverse transitions, give exact private configuration and operator workflow, targeted, composed and recovery commands, cleanup and unverified release matrix.
### Automated verification
- [x] `python3 -m unittest discover -v` — offline regression and scenario decisions pass.
- [x] `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` — on authorized local daemon only, fixture lifecycle remains isolated.
### Optional developer checks
- None. Live Cloud qualification is required release evidence outside this execution authorization.

## Test Strategy
Use unittest with real parsing, temporary archives, scripted process and HTTP boundaries, call ordering and report inspection. Keep configured release checks explicit. Report unavailable capabilities as gaps even if offline tests pass.

The developer separates suite acceptance from Cloud release qualification.
Implement every check, pass the available local runs and exercise the
integration workflows with controlled inputs. Obtain a clean independent
automated review before a local commit. Preserve unavailable live checks
as Cloud release blockers. Only successful live observations count for
installation, recovery and other release claims.

## Acceptance-Criteria Traceability
| AC in ticket order | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| 1 | release and Report | provenance, canaries, standalone/composed |
| 2 | staged inventory | missing prerequisite, administrator order |
| 3 | verified identity | read-only attachment and drift |
| 4 | install and smoke | local fresh, mounts, exact invocation |
| 5 | reuse | stable UID and revision |
| 6 | fault rehearsals | three operations, temporal observations and recovery |
| 7 | dedicated workflows | ownership, retry, worker and replacement |
| 8 | common controls | hostname parity and independent public path |
| 9 | maintenance | mixed rejection, protected rollback and architecture matrix |
| 10 | replacement | matched restores and retained data |
| 11 | reporting and README | gaps and save-before-cleanup |
| 12 | suite/candidate.py, source selection | test_source_selection, local checkout build |
| 13 | suite/local.py and guest bootstrap | live dependency, Prepare, Check and gap evidence |
| 14 | suite/virtual.py, Dockerfile.guest, boot.sh and guest.py | fail-closed capacity and coexistence rehearsal |
| 15 | suite/cloud.py profile gate, suite/local.py isolated preflight | hostname matching, node and path diagnostics |

## Risks and Rollback/Recovery
On identity loss stop mutations and retain safe recovery identifiers. Never clear installer state to bypass drift. Restore faults only on the pinned allocation, preserve original templates and backup sets and follow matching protected rollback. Report incomplete cleanup as failure. Remove opt-in integration independently of existing fixtures if needed.

## References
See overview, `tests/test_runner.py`, `tests/test_report.py`, and sibling Cloud `docs/runbook-k3s.md`, `platform/deploy/k3s/README.md`, `network_preflight.go` and `phase1-acceptance/verify.py`. The selected release's packaged runbook governs actual calls.

## Implementation decisions and verification boundary

The opt-in entry point is python3 -m suite cloud CASE --config FILE.
CLOUD.md specifies the required trusted operator contract and individual
commands. Allocate each dedicated case separately using an exclusive
allocator lease, cluster annotation, context, node and cluster identifiers.
Keep successful standalone installations for attachment. Reuse Report's
existing private persistence and failure rules without changing fixture
defaults. For full integration, site-specific operator software and infrastructure
must be provided by the test owner. No published version, designated installation site, protected
inputs, pack or matched recovery artifacts were available. The checked
steps above describe the implemented harness and its automated offline
verification plus the network-isolated local Docker fixture regression.
They do not close the ticket's actual Cloud acceptance criteria. Obtain
a separately authorized designated test site and a selected candidate or release before collecting
that evidence.

## Additional local provisioning phase

The developer authorized a suite-owned KVM guest inside Docker for local
verification, including a verified public guest image and temporary virtual
disks. Keep the separate developer installation, host services, real disks,
existing clusters and external test endpoints out of scope. Use the added
cloud local command without a site operator. Build the guest from a pinned
Debian root and pinned K3s binaries. Restrict physical device access to
/dev/kvm, cap CPU, RAM, logs and virtual disk, and check memory and disk
headroom before allocation. Enforce Docker network none, no published ports
or host mounts and a restricted QEMU network. Validate container, cluster
and node ownership. Use a private in-container SSH client with fresh keys.
Clean only the journaled container and image and retain the report.

Run the actual guard preparation and installer Prepare, retry and Check.
Exercise Traefik, cert-manager, TLS PostgreSQL, Longhorn encrypted RWO and
RWX, matched ordinary and guarded receivers, candidate platform digests,
the protected image launcher and negative verify-nodes inside this guest.
Keep the image probe separate from an installer-managed deployment. No
node label or serving identity is issued. Report Auth and independent
public connectivity as unmet and block dependent work, preserving the
nonzero status. On dedicated sites require an explicit publicControl
hostname matching every applicable profile before inspection. Never
relax successful verify-nodes for node promotion or replace the public
endpoint with an internal mock.
