# Reusable environments Code Review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline on main at 36e1fa5. The 12 commits ahead of origin/main predate this ticket's implementation. No staged files. Reviewed the unstaged CLI, environment, local image verification, scenario, VM and guide changes, untracked reusable module and tests, ticket, research and both plans. Traced candidate selection, live fixture health, installation and application requests, lock acquisition, reporting and ownership-checked destruction. No sibling edits.

## Findings

### [P2] Remove interrupted credential copies with their guest

- Location: `suite/reusable.py:127` and `suite/environment.py:33` (post-fix anchors).
- Scenario: Kill the process after reconstructing a storage passphrase or during a journal replacement.
- Impact: The named journal could disappear on destruction while a private credential copy remained on disk outside the known cleanup paths.
- Evidence: TemporaryDirectory cleanup requires unwinding, and the atomic writer leaves a named file until replacement. The regression test interrupts replacement, verifies the stranded credential copy and simulates a leftover work directory.
- Fix: Keep guest work after creation and password-bearing journal writes inside a private directory bound to the validated name and random scope. Remove the directory after resource cleanup and before unlinking the journal so failed cleanup remains retryable.

## Findings Resolved in This Context

Implemented the cleanup fix in Guest and the shared atomic writer and final cleanup hook. Added interrupted-write, nested symlink isolation and live teardown assertions and documented the directory. Rechecked the diff, cleanup order, scope validation and error paths. No open findings.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Provision once, prepare without Cloud, install once and reuse | `exercise` in `suite/reusable.py` splits InstalledFixture stages at verify-nodes and isolation | GuestLive compares guest, build, images, stages, installation and distinct applications across processes. Lifecycle.test_transitions checks exact calls and grouped selection | implemented |
| Scoped reset, invalidation and exclusion | dispatch flock, prerequisites, restore, scenarios journal and Scenarios.resume_reset | Lifecycle lease, drift, dependency, failed case and reset tests exercise interrupted deletion, unrelated sales controls and identity mismatch | implemented |
| Disruptive isolation and recovery | CLI and dispatch allow only application cases, generic commands reject retained state, cleanup verifies scope, label, ID and image | Selection, recovery, destroy, interrupted files and live teardown tests | implemented |
| Private evidence and operating guide | CLOUD.md and README.md, private journal, projected inspection and per-action reports | Lifecycle.test_private_evidence and live report and kubeconfig assertions | implemented |

## Active Project Guardrails

None recorded. Local KVM isolation, administrator guard, eligibility, TLS and preflight checks remain in place.

## Open Questions and Assumptions

None.

## Verification Results

- PASS — `python3 -m unittest tests.test_reusable.Lifecycle.test_create_clean -v`.
- FAIL then PASS — `python3 -m unittest tests.test_reusable.Lifecycle.test_interrupted_private_files -v` initially lacked Guest.scratch and passed after the fix.
- PASS — `python3 -m unittest tests.test_reusable tests.test_environment tests.test_local_install tests.test_scenarios tests.test_regressions -v` ran 40 with 4 opt-in skips.
- PASS — `python3 -m unittest discover -v` ran 144 with 23 opt-in skips.
- PASS — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_reusable.GuestLive -v` in 1398.320 seconds with unchanged code. First report `8f58bde3d7cef736360d78e78731add6`, destruction report `de9f4d42316cf5d1b23e7990740d396a`. Verified removal of container, image, journal and scratch directory.
- PASS — `git diff --check && git diff --cached --check` and `git ls-files --others --exclude-standard -z | xargs -0 -n1 git diff --check --no-index /dev/null` produced no whitespace diagnostics. No-index comparisons report added content as different.

## Residual Risks and Optional Developer Checks

Interruption, drift and contention were injected offline. The live test exercised normal cross-process use and cleanup on one local candidate. No optional developer checks.

## Disposition

fixes-applied
