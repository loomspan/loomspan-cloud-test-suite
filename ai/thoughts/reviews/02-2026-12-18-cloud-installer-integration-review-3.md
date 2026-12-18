# Cloud installer integration Code Review — Cycle 3

## Scope and Repository State

Reviewed the Full 5-Step Pipeline change against main 8223d41, the preceding
fixture ticket. No staged changes. Included the tracked CLI, runner, Docker,
lifecycle and documentation edits, new guest, packaging, operator and scenario
code, tests, ticket 02, research and plans. Excluded unrelated ticket 03 and
prior reviews. Compared API, installer, network and manifest contracts with
the sibling Cloud checkout at ad6619c. Traced selection, pinning, owner checks,
failure paths, terminal privacy, report persistence and cleanup before comparing
the implementation with the plans.

## Findings

No outstanding actionable findings.

## Findings Resolved in This Context

### [P1] Retain a successful invocation trace for recovery

- Location: `suite/smoke.py:49`
- Scenario: The newly created recovery application published and invoked successfully with Cloud's default ONERROR policy.
- Impact: The operator could lack the trace required for a meaningful backup and restore comparison.
- Evidence: Cloud migration 00002_owner_applications.sql line 16 sets ONERROR. Cloud backend.go line 84 registers the trace policy PUT. The recovery regression observed zero PUTs before the fix.
- Fix: Set ALWAYS on the new dedicated recovery application before publication, require HTTP 204 and document the persistence prerequisite. Other scenarios retain their settings.

### [P2] Preserve the failed deployment probe path

- Location: `suite/cloud.py:293`
- Scenario: Public HTTPS fails after successful promotion while Initialize, Recover or Reconcile repeats preflight.
- Impact: A generic failure hid the failing node and path.
- Evidence: The new test observed installer instead of the guarded HTTPS diagnostic. Cloud cli.go emits the context before the exact probe failure.
- Fix: Share the existing allowlist with deployment commands. Reject unexpected extra text without persisting it. Negative rehearsals still validate their dedicated fault separately.

### [P2] Record platform observations after topology or version changes

- Location: `suite/rehearsal.py:94` and `suite/rehearsal.py:150`
- Scenario: The worker and maintenance paths discarded the updated measured platform inventory.
- Impact: Reports could omit the worker's architecture and execution mode or describe only the pre-upgrade platform.
- Evidence: The dedicated transition regression failed with missing inventory. The original workflow inventory precedes worker join.
- Fix: Validate worker architecture and execution before join and retain the measured inventory for the worker and both maintenance phases.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1, 12 provenance and explicit selection | candidate, release and runner | release binding, source selection, retained checkout report | implemented |
| 2, 8, 15 prerequisites and public opt-in | Target inventory, administrator, installer, promotion and local offline preflight | inventory order, hostname validation, safe diagnostics | implemented |
| 3–5 install, attach, smoke and reconcile | workflow, Target.health and Application | composed and read-only attachment, drift, platform validation | implemented |
| 6 failed preflight | rehearsal.fault, audit and terminal | preflight order, negative prompt and fault recovery | implemented |
| 7, 9 dedicated transitions | worker, interruptions and maintenance | dedicated transitions, maintenance and rollback | implemented |
| 10 recovery and Gate 6 | backup, recovered and trace setting | paired restore, credential and trace mismatch tests | implemented |
| 11 diagnostics and commands | run_cloud, run_local, CLOUD.md | safe evidence, cleanup and canary tests | implemented |
| 13–14 provisioning and coexistence | virtual, guest build, local and scoped destruction | capacity, isolation and cleanup tests, retained guest report | implemented |

## Active Project Guardrails

None recorded. The full profile remains appropriate for privileged lifecycle and external contracts.

## Open Questions and Assumptions

Assumes the authorized operator independently enforces exclusive allocation, observation completeness, and protected data handling. Configured workflows were tested with controlled inputs.

## Verification Results

- FAIL then PASS — `python3 -m unittest tests.test_cloud.CloudTests.{test_deployment_probe_diagnostic,test_replacement_recovery,test_dedicated_transitions}` — three pre-fix regressions reproduced, then passed.
- PASS — `python3 -m unittest tests.test_cloud tests.test_local -q` — 28 discovered, one opt-in skip.
- PASS — `python3 -m unittest discover -q` — 52 discovered, six opt-in skips.
- PASS — `git diff --check` — tracked edits clean. Reinspected new source and tests after changes.
- NOT RUN — `LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live tests.test_live_cloud -v` and `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` — unchanged local paths. Independently checked retained report e4da667f0df5874311c35fe75ccb04bd against current Cloud HEAD. Sixteen local checks passed, two external dependencies were unmet, three dependent steps skipped, cleanup destroyed the allocation and overall status was fail as intended.
- NOT RUN — designated site commands in CLOUD.md. No external target authority, published version or hosted dependencies.

## Residual Risks and Optional Developer Checks

Release remains blocked on actual successful public controls, Auth, live installation, attachment, unchanged reconciliation, publication, fault rehearsals, worker and native architecture matrix, maintenance, rollback and replacement recovery. A controlled response cannot demonstrate live operator behavior or storage consistency.

## Disposition

fixes-applied. Fresh independent review required.
