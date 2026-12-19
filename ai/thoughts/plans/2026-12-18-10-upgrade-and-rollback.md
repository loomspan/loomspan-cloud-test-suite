# Cloud upgrade and rollback implementation plan

## Overview
- Ticket `ai/thoughts/tickets/2026-12-18-10-upgrade-and-rollback.md`
- Research `ai/thoughts/research/2026-12-18-10-upgrade-and-rollback.md`
- Prove compatible Cloud workload changes A → B → A on one populated disposable installation at fixed K3s and guard configuration.

## Current State

`suite/runner.py` routes local-maintenance to `suite/local.py:run_local`. Its single baseline uses `candidate.select` and `release.Release` to authenticate the build report, bundles and OCI archives. `local_images.workloads` derives guest images once. `InstalledFixture.credentials` assumes bootstrap and active backend match. `MaintenanceFixture.snapshot` rejects image changes. Its `Persistence` already checks a confirmed publication, Owner and Manager access, variable use, quotas and exact invocation history. Site maintenance also changes guard and cluster inputs and requires an external target.

## Desired End State

One private checkout selection drives real Initialize on A and two real Reconciles with matching installer and explicit image pairs. Each stage must prove the same application serves a fresh expected response. Fail closed before an unreviewed combination runs. Attribute observed images, preserved controls, failure and cleanup to one report.

## Scope
### In scope
- A dedicated local-upgrade case, pair qualification, guest image derivation, transition assertions, reports, documentation and offline plus KVM tests.
### Out of scope
- Published or external targets, K3s or guard changes, schema migration or downgrade guarantees, edits to either sibling repository, production recovery and release credit.

## Active Project Guardrails

None recorded.

## Impact and Risk Analysis

The reviewed clean Cloud commits are A `ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691` and B `fc17d8a99f224536555b6143b949c55a05cbfbd7`. Their platform and execution-engine diff leaves schema, installer, guard, engine and Framework pin unchanged. Documentation and comment edits can still yield identical executable content. Reused beta labels, changed receipt hashes, index annotations, timestamps and guest layers alone cannot prove an upgrade. A shared engine is legitimate if backend content changes. Cloud's runbook and deploy/k3s README support compatible explicit image reconciliation. Restrict both directions to reviewed compatibility. Version ordering or matching guards alone cannot establish schema safety.

## Implementation Approach

Keep the existing single-release and site paths strict. Add a sibling maintenance fixture using the same setup and persistence. Use a reviewed ordered commit allowlist for this initial rehearsal, with artifact checks independent of Git identity. Extend only after checking schema, configuration, guard, installer and execution compatibility. Never manufacture differences or use a pre-guard revision if the proposed pair fails. Record a missing distinct build as a blocker for live proof.

## Phase 1: Qualify the pair before provisioning

### Changes
- [x] `suite/local_upgrade.py` — add selection_from and load_pair for private JSON with exactly source=checkout, candidate=A run ID and upgrade=B run ID. Require distinct lowercase 32-hex IDs. Use local.baseline under separate A/B roots. Validate clean reviewed commits, input digests, matching checkout and bundle versions per build, amd64 host, both architectures, matching Framework and compatible guard bytes. Keep report-bound receipt, installer, bundle and per-role archive/index/platform evidence. Validate base amd64 content through digest-checked manifest and config reads in `suite/local_images.py`. Require a different workload filesystem layer sequence for at least one role and distinct corresponding platform and bundle identities. Reject mismatched role provenance, partial artifacts and same-content rebuilds.
- [x] `tests/test_local_upgrade.py` — test successful same-label selection and fail-closed config, provenance and content cases.

### Automated verification
- [x] `python3 -m unittest tests.test_local_upgrade -v` rejects invalid inputs before provisioning.

### Optional developer checks
- None.

## Phase 2: Run and verify both transitions

### Changes
- [x] `suite/runner.py` CLOUD and run_cloud, `suite/local.py` run_local — add local-upgrade with exclusive installed, authenticated, scenario_grace settings. Recheck selection on load. Store both builds before cluster creation. Use network, baseline, upgrade, rollback checks with blocked successors, sanitized errors, connected gaps, releaseCredit false and existing owned cleanup.
- [x] `suite/local_images.py` workloads and derive — share one compiled executor and trust inputs, isolate output paths, retain immutable A/B effective releases and verify imports via Local.workloads. Keep A active for initialization. Ensure identical base images derive identically. Bind target installer, both references and ProbeImage to the selected release before each Reconcile. Preserve every other profile field and validate exact expected profile bytes before and after each change.
- [x] `suite/local_install.py` InstalledFixture.credentials — anchor immutable bootstrap Image to the verified initializing backend throughout. Keep all current workload checks against the active release and default single-build behavior.
- [x] `suite/local_upgrade.py` UpgradeFixture extending MaintenanceFixture, `suite/local_maintenance.py` shared hooks where needed — reuse exercise, baseline, Persistence.verify, disposable, reconcile, settings_file and private_state. Before each mutation verify current health, ownership, boot, private state and target pair. Use retained effective images for return. Update lab and fixture references consistently. Require two control HEADs and successful installer diagnostics per transition. Reinspect deployment, controller chain, pod and CRI identity against the exact target. Require new pods and containers for changed images and new instance for changed engine. Preserve stable deployment, installation, node, policy, guard revision, permissions, storage, issuer, credentials and settings. Compare profile only against its predicted target, never rebaseline from observed drift. Check the original receipt and increasing history after each fresh invocation. Save role identities, guard and transition evidence before and after without secrets or raw diagnostics.
- [x] `tests/test_local_upgrade.py` — cover ordering, stale and mixed identities, private drift, ownership and partial failure.

### Automated verification
- [x] `python3 -m unittest tests.test_local_upgrade tests.test_local_install tests.test_local_maintenance tests.test_local_retry -v` verifies isolation and compatibility with prior scenarios.

### Optional developer checks
- None.

## Phase 3: Demonstrate the rehearsal

### Changes
- [x] `tests/test_local_upgrade.py` GuestLive — opt in only with KVM and two build IDs. Verify serialized evidence, cleanup and untouched sentinel kubeconfig.
- [x] `CLOUD.md` — document clean Git builds, private config, reviewed pair, same-label checks, simulated services and workload overrides, failure recovery and live command. Distinguish fixed K3s and site maintenance.

### Automated verification
- [x] `python3 -m unittest discover -v` with live flags unset passes offline.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE="$A" LOOMSPAN_UPGRADE="$B" python3 -m unittest tests.test_local_upgrade.GuestLive -v` with qualified IDs proves both transitions and cleanup. A skip gives no live credit.

### Optional developer checks
- None.

## Test Strategy

Exercise selection and drift with offline unittest fixtures. Reserve actual image imports, protected rollout, publication continuity and cleanup proof for the isolated guest.

## Acceptance-Criteria Traceability
| Acceptance criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| Distinct A and B, same result | load_pair, Persistence.verify | same-label content tests and live history 1 → 2 |
| Controls and state | inspect, private_state and pair gates | mixed identities, secret and policy drift, live encryption |
| Compatible return | A Reconcile and reinspection | exact effective A identities, original receipt and history 3 |
| Safe reports and cleanup | run_local group and finally | blocked steps, sentinel, redaction and guest removal |

## Risks and Rollback/Recovery

Reconcile may partially apply on timeout. Stop subsequent transitions on any failed proof. Never infer refusal from a timeout or force an older image onto uncertain data. Preserve the report and retained builds. For a known compatible partial update Cloud documents retry with the same intended pair after diagnosis. Destroy only the owned guest and rerun from A for fresh evidence. Never alter host disks or existing installations.

## References
- Ticket and research above, `CLOUD.md` Local maintenance, `suite/cloud.py` Target.health, `../loomspan-cloud/docs/runbook-k3s.md`, `../loomspan-cloud/platform/deploy/k3s/README.md` and `reconcile.go`.

## Execution notes

- Expected compatible guard bytes. Found different Go package hashes on both architectures. Both verified artifacts differ in exactly 166 guard bytes per architecture, confined to GNU and Go build IDs and two copies of VCS revision and timestamp in `.rodata` and `.go.buildinfo`. Executable text matches. The source diff leaves the helper, rendered rules and installer logic unchanged. Cloud preflight identifies the revision by rules digest and probes both paths. Comparing unqualified package equality would reject these compatible builds. Pin the four **exact** reviewed helper hashes to their ordered commits and architectures, keep A's installed plugin throughout and reject all unreviewed combinations. Never normalize hashes in the suite.

- Require distinct receipt payload SHA-256 in addition to amd64 layer, platform and index changes for at least one role. The stock Cloud receipt supplies this extra check against metadata-only rebuilds.
- Extend `tests/test_local_install.py` to exercise the existing credential fixture with different bootstrap and active backends. Check the installed A CNI binary digest at every health inspection alongside the guard fingerprint, workload marker and installer preflight. Cloud's `internal/engineguard/prepare_linux.go` installs this binary at `/var/lib/rancher/k3s/data/cni/loomspan-guard`.
