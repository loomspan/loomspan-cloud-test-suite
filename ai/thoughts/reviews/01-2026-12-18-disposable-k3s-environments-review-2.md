# 01 Disposable K3s environments Code Review — Cycle 2

## Scope and Repository State

Reviewed main at d985584 against origin/main at the same commit. There was no staged delta. Reviewed the working README, ticket 01, untracked suite, tests, ignore rules, research and both plans. Preserved the unrelated ticket 02 and 03 edits. The Full 5-Step Pipeline remains appropriate for lifecycle and ownership changes.

## Findings

No open actionable findings.

## Findings Resolved in This Context

### [P2] Reject stopped worker containers during reuse

- Location: `suite/environment.py:154` before the fix, in Environment.verify.
- Scenario: A worker pauses or exits after its last Ready update. Docker inspect still returns the expected resource ID, name and label. Kubernetes can still report Ready.
- Impact: A data check can run successfully on an unhealthy named installation. An alias of the same lab also bypassed the Docker status check.
- Evidence: The focused regression failed all four subcases for paused and exited states through owner and alias. The same cases now pass and teardown still succeeds.
- Fix: Validate running status on each locally journaled node when checking the environment and local aliases. Keep removal independent of health. Extend the fake Docker response and exercise both access paths.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1 Topology and host isolation | Local socket, isolated bridge, explicit in-container config, observed pod assignments | Lifecycle topology, Live default and reuse, host config fingerprint | implemented |
| 2 Scenario selection | Scenario declarations, select and execute | Runner selection, missing image and capacity | implemented |
| 3 Repeatable checks | Per-check challenges and UID-guarded cleanup | Stale readback, live basic and data rerun | implemented |
| 4 Existing target | Explicit server, cluster and marker verification, named target restrictions | Attach tests including sentinel preservation | implemented |
| 5 Unsafe reuse | Container status, observed UIDs, marker and dirty journals | Stale Ready regression, replacement and dirty alias tests | implemented |
| 6 Composed runs | Separate disruptive batch and cleanup in finally | Full live run, injected setup failure | implemented |
| 7 Recovery | Persisted labels and IDs, retained failure option | Interrupted create, live cleanup retry, retention and removal failure | implemented |
| 8 Evidence | Private atomic JSON, timestamped steps and controlled reason codes | Evidence canaries, parsed statuses and placement | implemented |
| 9 Operations | Local guide and ignore rules | CLI help, ignore probes and live prerequisites | implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

None.

## Verification Results

Ubuntu WSL2 from the repository root.

- FAIL then PASS — `python3 -m unittest tests.test_environment.Lifecycle.test_stale_ready_worker -v` before and after the change.
- PASS — `python3 -m unittest tests.test_environment -v` and `python3 -m unittest tests.test_runner tests.test_report -v`.
- PASS — `python3 -m unittest discover -v` with 19 offline tests and four opt-in skips after the fix.
- PASS — `python3 -m suite --help`, `git check-ignore -v .suite/reports/run.json kubeconfig .env`, `git diff --check`, `git diff --cached --check` and `git status --short`.
- PASS — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` ran all four live cases using the original implementation.
- PASS — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live.Live.test_reuse -v` reverified the changed behavior on a new two-node lab including attachment after the fix.
- PASS — `docker --host=unix:///var/run/docker.sock ps -a --filter label=loomspan.suite` and `docker --host=unix:///var/run/docker.sock network ls --filter label=loomspan.suite` showed empty inventories.

## Residual Risks and Optional Developer Checks

The paused and exited worker conditions were simulated offline. Live tests used only new suite-owned labs. A genuinely external target without a local owner journal relies on Kubernetes Ready observations for workers. The suite assumes a trusted Docker daemon and exclusive use as documented.

## Disposition

`fixes-applied`. The fix preserves identity-based destruction and changes no persisted format. A fresh independent review is required.
