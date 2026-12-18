# Cloud installer integration testing plan

## Change Summary
Exercise the opt-in release path through the locked CLI, runner, selected bundle, live observation boundaries and private Report. Distinguish harness correctness from release evidence. The design lens records no active guardrails.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Provenance | wrong binary or mixed releases | independent pins, manifest, digest and platform comparisons |
| Authority | accidental writes or leaked credentials | target and call assertions, canary scans |
| Installation | partial setup reported healthy | dependency skips and live workload checks |
| Protection | unsafe fallback or late preflight | ordered observations and explicit inconclusive paths |
| Recovery | stale or unrelated publication | paired backups, identities and exact invocation |

## Existing Coverage and Environment Constraints
Python 3.8+ unittest discovery, temporary HOME and fake Docker in tests/test_environment.py, tests/fake.py, tests/test_runner.py and tests/test_report.py cover fixture lifecycle only. tests/test_live.py requires explicit opt-in, local trusted privileged Docker and cached K3s and pause images. Keep Cloud opt-in independent. Only disposable local Docker checks and public image pulls authorized here. Do not read secrets or use existing clusters, production or external targets. Configured release runs require authenticated archives, approved infrastructure, protected operator inputs, control endpoints, deterministic pack and recovery sources. These were not supplied.

## Failing Test First
- Name: test_missing_release_blocks_install
- Type: offline CLI acceptance
- Location: `tests/test_cloud.py`
- Arrange/Act/Assert: use private temporary HOME, select standalone Cloud installation with missing bundle, expect nonzero and persisted unmet release step with blocked dependents and zero mutations.
- Expected pre-fix failure: parser rejects Cloud selection before creating a report.

## Tests to Add or Update
All cases below belong in `tests/test_cloud.py`. Use unittest subtests, temporary files and recorded calls. Run real decision and serialization code. Supply sanitized observations at process, operator and transport boundaries only.

### 1. `test_release_binding`
- Offline archive and process contract. Build tiny packaged trees for both Linux architectures with sidecars and digest-pinned manifests. Assert independent SHA256, version, host/node distinction and guard checksum. Reject traversal, links, duplicate entries, altered bytes, wrong architecture, mutable images and mismatched versions before execution.

### 2. `test_inventory_and_install_order`
- Offline integration. Feed single-node Kubernetes JSON, node observations and control outcomes. Remove each required dependency in turn and assert named unmet reason and no dependent calls. Reject stale cluster, topology and context. Assert administrator preparation, restart, installer Prepare, read-only Check, live verification and promotion in order. Swap UID before promotion. Exercise local and public names with identical guard checks, distinct independent public control and no callback. An exit-zero Check cannot imply verified controls.

### 3. `test_composed_install_and_attach`
- Runner and HTTP contract. Script guarded Ready singleton pods, actual image IDs, encrypted claims, mounts and certificates. Capture selected revision and deterministic result. Assert standalone and composed installation records, same identity across scenarios and unchanged engine UID and publication after reconcile. Reject wrong result, stale revision, detached claim, extra pod, missing handler, failed TLS or changed identity. Verify compatible attachment skips fresh and all incompatible or unhealthy attachment paths make zero writes.

### 4. `test_preflight_failure_order`
- Dedicated scenario contract. For initialize, reconcile and recover, script healthy baseline, broken control or guarded path, specific diagnostic, restoration and prior invocation where available. Assert failed control remains inconclusive. Inject a prompt, transient durable mutation, drain, route change, wrong node, unrelated exit, missing observation or failed restoration and require non-success. Allow only expected temporary probes and verify cleanup.

### 5. `test_dedicated_transitions`
- Lifecycle contract. Reject shared or aliased targets before effects. Script interruption, conflicting template, retry, worker admission and replacement. Require preserved backup, quarantine until fresh verification, one backend and one engine, changed replacement UID and restored publication. Exercise upgrade, mixed rejection and rollback. Fail on policy UID replacement, stale sandbox, unguarded startup, mismatched probe or missing architecture provenance. Separate emulation from native coverage.

### 6. `test_replacement_recovery`
- Recovery contract. Supply distinct pinned clusters, quiesced matching backup references and encrypted detached RWX/RWO handles. Assert local promotion before serving, both recover arguments, renewed internal credentials, original protected data, history, trace and exact result. Reject source reuse, missing history, mismatched backup or absent restoration evidence. Verify Gate 6 records survive cleanup.

### 7. `test_safe_evidence_and_cleanup`
- CLI and persistence. Inject canaries into config paths, tool streams, exception messages, metadata, prompts and API responses. Scan stdout, stderr, retained reports and journals. Assert private permissions, fixed reasons, evidence saved before cleanup, independent cleanup failure, timeout, interruption and blocked steps. No operator assertion alone can generate a live pass.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_cloud -v`
- Related suite: `python3 -m unittest tests.test_runner tests.test_report tests.test_environment -v`
- Full safe suite: `python3 -m unittest discover -v` with live flags unset.
- Explicit local disposable regression: `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` on the authorized local daemon only. This exercises fixtures only.

## Optional Developer Checks
None. The configured release matrix is required for release claims. Use the implemented README commands in a separately authorized environment and record every missing observation until then.

## Exit Criteria
The developer requires implemented checks, successful available local
verification, controlled integration coverage and clean independent
automated review before a local commit. Track the live release gate
separately. An unavailable live dependency never waives a failed test
or missing implementation.

- [x] Observe the intended initial parser failure, then pass the focused and broad safe suites.
- [x] Map AC 1–5 to tests 1–3 and 7, AC 6–10 to tests 2 and 4–6, AC 11 to test 7 and documented commands.
- [x] Demonstrate no unintended live access or destructive effects and cover failure, recovery and privacy boundaries.
- [x] Report unrun or blocked checks and remaining implementation gaps separately. No simulated or fixture run closes a real release criterion.

## Cloud release gate

- [ ] Require actual selected-release evidence for fresh, composed, attachment, failure, maintenance and recovery across applicable local/public and architecture cases before claiming qualification. Record controls, identities, timestamps and cleanup results.

## Implementation verification

The pre-change CLI acceptance test raised SystemExit 2 on the unknown cloud command.
All nine Cloud tests passed after implementation. The 28 offline tests passed,
with five live tests skipped. All four fixture tests passed separately with
an empty temporary HOME and unshare -Urn, which isolates IP networking while
allowing the fixed local Docker Unix socket. The first unrestricted test
request was rejected by automated review. See CLOUD.md for configured
commands and site integration requirements. Tests exercise scripted
process, operator and HTTP responses and cannot establish live protection,
actual restoration or release compatibility. The full selected-release
matrix remains outstanding. The site's audit completeness, lease release,
real protected terminal and backup integration need live verification.

## Development build follow-up (AC1, AC12)

Test both explicit selectors with test_source_selection. Reject mixed or
missing inputs, allow no implicit fallback, require a successful build report,
verify retained OCI and installer pins, and exercise composed reuse with
the original candidate identity. Exercise Cloud's real source build and
prepublication packaging from a private copy of the current checkout with
the locked local Framework source. Keep native versus emulated build probes
separate from installation results. Testing a published baseline is still
unavailable until Cloud publishes one.

### Actual prepublication build and local negative control

Cloud 1.0.0-beta.10 at ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691 was built in
a private temporary snapshot. Cloud's Hosted Framework fetch test initially
failed on the exported tree without Git metadata. The independent local Git
clone fixed its git archive HEAD requirement. The pinned engine and backend
gates, workload-images via a disposable Buildx builder and loopback registry,
and installer-bundles succeeded in the staged run. Native amd64 and emulated
arm64 backend asset checks returned the exact product and Framework version.
Both installer bundles were accepted by suite.release.Release. The archive
SHA256 values were a93ca99b74153c50268894557736e35ef9b2416536f15f961812ed4d7770ec84
(amd64) and 11103ee8838309c534625d67551be5d365c2915cfb7539afe8459e8e5a083b66
(arm64). The backend index was c008bd1857a7795329f145f727c552acab6e90b5f91f22715a3389d5cfca609c
and engine index 8752fdf96f65d9236539c0a99651cc18509b7fabb796669676eec81f90e1e538.
Cloud's verify-image.sh passed on amd64 with the candidate engine, including
launcher refusal without guard, readiness, wrong key, management mTLS and
termination. The script creates its own temporary fixture identities.
The two temporary image references, registry and builder were removed.

Using these exact archive pins, tests.test_live_cloud.bare_cluster passed
inside unshare -Urn on a freshly provisioned disposable K3s server. Prepare
and retry preserved namespace and RuntimeClass UIDs. Check returned the
expected nonzero result naming missing Traefik, Longhorn CSI, cert-manager
and unverified IPv4 inventory. Prepared objects were unchanged, and the
fixture was cleaned. This is prerequisite and retry evidence only. No
designated Cloud dependencies, published baseline, full installation, live
network controls, native arm64 run or recovery were verified.

### Reusable CLI candidate

The clean CLI build completed with candidate 97b317593bfb96d9cce3ac693f3adca8.
Use this run's report and candidate directory under ~/.loomspan-suite for
reuse. Earlier independent CLI attempts stopped at source gates, including a
frontend failure under concurrent load. The clean rerun passed without
skipping any gates. This is a separate build from the staged exercise above,
with its own SHA256 values. Both verified OCI indexes, the engine smoke,
and both packaged installer checks passed. On this host Linux amd64 runs
natively and arm64 is emulated. The command

    unshare -Urn env LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live_cloud -v

passed with the selected CLI candidate and cleaned up the temporary cluster.
The published path has offline contract coverage only. No live installation
or recovery acceptance criterion is inferred from these checks.

## Additional local environment coverage for AC13–15

Use tests/test_local.py to reject host contexts, site operators, public
controls, mismatched archives, under-sized hosts, missing KVM and unsafe
container networking before mutations. Check that interrupted provisioning
leaves a sanitized report and cleans only its own journal. Accept only
allowlisted node and failed-path diagnostics. Exercise the explicit
publicControl hostname gate in tests/test_cloud.py before site inspection.
Never perform real external test traffic on the local path.

For live coverage on this authorized host, run

    LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v

The test requires a second fresh disposable K3s sentinel with its own
marker and a private canary kubeconfig. Compare its identity, marker,
configuration, Docker ports and journal across the guest lifecycle.
Verify an independent cluster UID and a report with only the configured
external gaps and their dependent steps. Require a nonzero local result,
successful cleanup, observed guarded and positive receiver behavior,
snapshot readiness, encrypted read/write and expected DNS rejection.
This checks coexistence under isolation without probing a developer site.

The initial diagnostic guest (report 3259f75cfa068d0d6c0efa8059931c80)
needed CNI symlinks during bring-up. It exercised the real K3s,
administrator, Prepare, retry, Check, ingress TLS, database TLS, guarded
TCP and both Longhorn mount paths. It was destroyed. A manual isolated
engine image probe and negative verify-nodes were also exercised. The
clean run must confirm the corrected K3s plugin search path independently.

The clean coexistence test above passed in 743.163 seconds. Private
report e4da667f0df5874311c35fe75ccb04bd recorded 16 successful local
steps. These include the candidate image indexes and platform configs,
verified ingress TLS, PostgreSQL backend login and privilege checks,
guard startup with mTLS snapshot readiness, dm-crypt RWO and RWX read/write,
NFS 4.1, all nine Check observations, and the expected negative control
DNS preflight on loomspan-lab. The underlying run correctly returned 1.
Auth and public control were unmet. Successful verification, Initialize
and application smoke remained blocked. The separate fixture, its marker
and connection files were unchanged. Both allocated environments were
destroyed and their journals and the guest image were absent afterwards.
The report was private and sensitive marker checks passed.

The broad command python3 -m unittest discover -v passed 39 tests with
six opt-in skips. Controlled inputs cover the integration workflows,
including denial of missing public opt-in, wrong recovery sets, incomplete
SQLite backups, changed traces and reused credentials. Cleanup tests
cover ownership refusal and scoped retries. git diff --check passed.
Independent automated review remains required before a local commit.

### Remaining release evidence

| Evidence not established in this environment | Required designated setup |
| --- | --- |
| Successful public control and real eligibility | Explicit matching publicControl and PublicHost on a site with authorized independent DNS and HTTPS egress, private and NFS receivers |
| Backend and full application startup, actual publish/invoke, attachment and stable reconciliation | Supabase project, migration credentials, tested hook and consent RPC, HTTPS ingress, deterministic pack and bearer session |
| Failed preflight on all three deployment operations and previous deployment survival | Dedicated controllable receivers, installed app, authenticated snapshots and isolated operator |
| Worker quarantine and promotion, replacement, revision drift, upgrade and rollback | Separately owned nodes, previous and next matching protected artifacts, versioned K3s rollback and native architecture coverage |
| Recovery and Gate 6 | Distinct replacement cluster, matched backup handles, encrypted data and history, original confirmed publication and protected recovery inputs |

No Cloud version has been published. The version-pinned path has offline
coverage only. An emulated image smoke cannot establish native arm64
node preflight or live recovery. These remain release qualification gaps.
