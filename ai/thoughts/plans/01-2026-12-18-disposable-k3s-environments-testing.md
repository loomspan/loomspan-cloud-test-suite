# Disposable K3s environments testing plan

## Change Summary
Verify lifecycle, scheduling, scoped fixture installation and private evidence against the implementation plan. No active design guardrails.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Docker | wrong daemon or deletion | argv assertions, label and ID replacement, live inventory |
| Kubernetes | accidental host access, false placement | in-container commands, observed pod state |
| Reuse | stale data, changed installation, concurrent cleanup | challenge mismatch, lock, dirty retry |
| Scheduling | missing setup counted as pass | dependency and status matrix |
| Recovery | incomplete cleanup, credential leaks | interrupted create, retry, canary scan |

## Existing Coverage and Environment Constraints
No test harness or package manager exists. Archived PowerShell needs a historical installation and mutates it. Use Ubuntu Python 3.8 unittest, tempfile and mock. Default discovery must require no daemon, network or credentials. The user explicitly authorized local disposable WSL2 K3s verification with privileged Docker containers, pulling required public images if missing and cleaning up suite-created resources only. Do not access existing clusters, production or external targets. Exercise attachment with a new suite-created lab only.

## Failing Test First
- Name: `test_default_server`
- Type: offline lifecycle acceptance
- Location: `tests/test_environment.py`
- Arrange/Act/Assert: provision with no count using a recording command adapter in temporary state. Assert one server, no agents and a Ready observed UID.
- Expected pre-fix failure: suite lifecycle module or provisioning API is absent. Run before implementing and distinguish this failure from test discovery errors.

## Tests to Add or Update

### 1. `test_default_server`, topology and recovery cases
- Type and location: offline integration in `tests/test_environment.py`.
- Inputs and isolation: fake Docker outputs with resource names, full IDs, labels, gateway and K3s JSON. Record argv and writes, isolate HOME and poison ambient context values.
- Proves AC1, 5 and 7. Compare default and two nodes, distinct roles and UIDs, no host kubectl, mounts or ports. Reject invalid names/counts, duplicate names, concurrent operations, missing images, unready, missing, duplicate or replaced nodes and changed cluster identity.
- Edge cases: interrupt after bridge or node creation before ID save. Reload from disk, ensure exact matching retry only. Replace label or ID, inject daemon outage and removal failure. Verify no broad deletion, uncertainty retained, confirmed absence idempotent and unrelated resources intact.

### 2. Selection and dependency matrix
- Type and location: offline orchestration in `tests/test_runner.py`.
- Inputs and isolation: recording environment factory and fixture hooks for targeted, grouped and full requests.
- Proves AC2 and 6. Validate order, dependency deduplication, capacity, fresh versus verified starting state, one installation for compatible cases and separate disruptive identity. Reject unknown selection. Simulate missing prerequisite and setup exception, verify named reason, blocked descendants skipped without execution, healthy independent work and cleanup.
- Edge cases: failures before and after installation, interrupt during execution, report before disposal and explicit retention on failure only.

### 3. Reuse and attachment matrix
- Type and location: offline stateful Kubernetes fake in `tests/test_runner.py`.
- Inputs and isolation: marker UID and version, Ready nodes, fake pods, scoped objects and foreign sentinel in same namespace.
- Proves AC1, 3–5. Verify actual placement mismatch fails even if requested binding is correct. Run two compatible checks then rerun one with a fresh challenge on unchanged cluster. Return stale challenge and require failure. Verify scoped reset and foreign preservation.
- Edge cases: stale marker, wrong cluster, unhealthy target, replacement object, deletion error or leftover data. Refuse subsequent dirty reuse across reload. Explicit attachment skips fresh checks, rejects disruptive selection, never provisions, reinstalls or destroys.

### 4. Evidence and failure paths
- Type and location: offline CLI/report tests in `tests/test_report.py`.
- Inputs and isolation: temporary output, controlled clock or parsed UTC values, fake commands with canaries in stdout, stderr, exception and unexpected metadata.
- Proves AC6–9. Parse per-scenario statuses, topology, versions, IDs, timestamps and relevant event logs. Check private paths, no raw canaries or kubeconfig content in output, nonzero exit on unmet requirements, failures and cleanup errors.
- Edge cases: retained, interrupted, partial setup and simultaneous scenario and cleanup failure preserve original outcome and recovery handle.

### 5. Disposable WSL2 demonstration
- Type and location: opt-in live integration in `tests/test_live.py`.
- Inputs and isolation: require LOOMSPAN_LIVE=1, local Docker and unique new names with private state. Register cleanup before provisioning. No existing target arguments. Check default kubeconfig unchanged by local file fingerprint without printing contents or contacting host clusters.
- Proves AC1–8. Provision default then two nodes, inspect UIDs, actual Ready same-node and cross-node placements. Install fixture, run compatible group and independent rerun, confirm scoped cleanup, unchanged installation and foreign sentinel in own lab. Simulate attachment to this fixture and reject destructive work. Run full disposable workflow and verify dedicated identity and cleanup.
- Edge cases: inject setup failure and interruption at controlled boundaries, retry from persisted identity after process interruption, confirm only owned inventory removed and report survives. Use offline tests for unsafe mismatch cases. Record unavailable live prerequisites as gaps.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_environment -v`
- Related suite: `python3 -m unittest tests.test_runner tests.test_report -v`
- Full safe suite: `python3 -m unittest discover -v`
- CLI and hygiene: `python3 -m suite --help`, `git diff --check`, `git status --short` and `git check-ignore -v .suite/reports/run.json kubeconfig .env` (align sample paths with actual documented exclusions).
- Required configured verification for this run: check local daemon and cached images, pull only missing required public images, then `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v`. Verify cleanup by recorded IDs even on failure.

## Optional Developer Checks
- None.

## Exit Criteria
- [x] First red case fails for missing lifecycle support.
- [x] All offline tests pass and discovery skips live work by default.
- [x] Authorized live cases run successfully, or exact blockers and remaining gaps are reported without claiming a pass.
- [x] AC1–9 have executable evidence and the guide matches actual commands, requirements, privilege and recovery behavior.
- [x] No unauthorized live operations, leaked diagnostics, tracked generated files or unreported cleanup failures.
- [x] Material risks above covered and any optional observations clearly separate.

## Step 4 observations

The first focused test failed at import with ModuleNotFoundError for suite.
The local daemon already cached both images. A first live pod create failed
just after node readiness. Waiting for the default ServiceAccount before
pod creation passed the retry and all four live cases. Live interruption
was injected at destroy and retried from disk. Offline tests inject interrupts
during creation and scenario execution. No suite-labeled containers or
networks remained. Subsequent offline checks also cover CLI argument privacy
and omitting historical placements from the current report.
