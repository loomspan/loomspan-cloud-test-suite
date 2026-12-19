# Installer failure and retry Code Review — Cycle 2

## Scope and Repository State

Full 5-Step Pipeline. Main at 218717e is the Ticket 07 baseline. No staged changes. Reviewed the README and CLOUD guidance, cloud terminal, local runner, installer fixture, dispatch, untracked retry fixture, forwarding script, tests, ticket, research and plans. Excluded pending tickets 09–12. Compared behavior with guest ownership, report completion, authenticated session and Cloud rollout code.

## Findings

No remaining actionable findings.

## Findings Resolved in This Context

### [P3] Remove the extra blank line at EOF

- Location: `suite/local_retry.py:515` before correction.
- Scenario: The initial HEAD diff omitted new untracked files. Staging the ticket made the trailing blank line visible to Git.
- Impact: The staged whitespace check failed.
- Evidence: `git diff --cached --check` reported a new blank line at EOF.
- Fix: Removed one blank line. Rechecked the staged ticket, the unstaged changes and the full HEAD diff after staging the correction. Pending tickets 09–12 remained untracked.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Independently selected faults, diagnostics and next action | runner.run_cloud, selection_from, diagnostic, startup and observe_fault distinguish exact installer text, independent evidence and suite advice. The rollout loop in rollout.go resets both pending names before each poll. Engine readiness and backend controller and log checks still apply to either accepted list. | test_invalid_selection, test_fault_evidence and test_pending_backend reject extra targets, wrong causes, leaks and stale evidence. All nine case names have retained passes. | implemented |
| Interruption and partial writes | retry_proxy.forward blocks a successful write. terminal checks the signal. snapshot, checkpoints and preservation compare the two-entry prefix, next owned Secret and final storage inventory. | test_interrupt, test_foreign_checkpoint, test_preservation and reports ad35dadd and 2021ee27 show distinct kill points followed by authenticated A. | implemented |
| Correct prerequisite and retry safely | inventory checks preflight mutation. repromote verifies nodes. Quota removal uses UID. Database restoration checks TLS login before Reconcile. InstalledFixture rechecks guard, bindings and credentials. | a93e2ef2, 42fae25f, c1955a5e, ce15c208 and fa3ad03f cover issuer, eligibility, admission capacity, absent PostgreSQL endpoints and bad credentials. All reached authenticated A. | implemented |
| Preserve confirmed application or refuse conflict | exercise checks the receipt, current version and fresh invocation across Initialize. Conflict checks unchanged unowned Secret and stops. | test_repeat_receipt, 2ac18840 with two A matches and 3725d564 with zero checkpoints and no deployment followup | implemented |
| Reporting, ownership and cleanup | fault saves observations before restoration. owned pins the guest and node. run_local blocks downstream stages on failure and records destruction separately. | test_cleanup injects interruption, contract, restoration and destruction errors. All 20 inspected guest attempts recorded destruction, no release credit and no remaining journal. | implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The retained candidate was 97b317593bfb96d9cce3ac693f3adca8. Guest reports show behavior across attempts. They do not establish that every case passed in one uninterrupted matrix run.

## Verification Results

- FAIL — `git diff --cached --check` before correction, as described above.
- PASS — `git diff --cached --check`, `git diff --check` and `git diff HEAD --check` after correction.
- PASS — `python3 -m unittest tests.test_local_retry -q` and `python3 -m unittest discover -q` after correction.
- PASS — `python3 -m unittest tests.test_local_retry -v` — 11 passed, 9 gated.
- PASS — `python3 -m unittest tests.test_local_install tests.test_local_retry tests.test_regressions -v 2>&1 | tail -5` — 28 passed, 11 gated.
- PASS — `python3 -m unittest discover -v 2>&1 | tail -5` — 109 passed, 19 gated.
- PASS — `find ~/.loomspan-suite -maxdepth 1 -name "cloud-*.json"` — empty.
- PASS — retained report audit below returned true. The newest 20 reports at review time cover 17 retry attempts and the three installer controls. Two installer controls passed and the negative control correctly identified failed public HTTPS.

```sh
ls -t ~/.loomspan-suite/reports/*.json | head -20 | xargs jq -e -s "all(.[]; .environments[0] | .cleanup==\"destroyed\" and .releaseCredit==false and .steps[0].evidence.candidate==\"97b317593bfb96d9cce3ac693f3adca8\") and ([.[] | select(.status==\"pass\") | .environments[0] | select(.case) | .case] | unique | length)==9 and all(.[] | select(.status==\"pass\") | .environments[0] | select(.case); (.gaps==[] and all(.steps[]; .status==\"pass\") and (if .case==\"conflict\" then .expectedFault.observation==\"unowned-unchanged\" else .steps[-1].reset==\"complete\" and ([.steps[-1].operations[] | select(.operation==\"invoke\") | .matched]==(if .case==\"repeat\" then [\"A\",\"A\"] else [\"A\"] end)) end)))"
```

- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_retry.GuestLive -v` — independently checked retained guest outcomes and reran offline tests. Only whitespace changed in the implementation.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_install.GuestLive -v` — same retained evidence rationale.

## Residual Risks and Optional Developer Checks

The invalid-credentials attempt 6c202358 failed closed with unexpected-kubectl-error before the successful fa3ad03f run. The sanitized report cannot establish the underlying cause. Database timing remains a repeatability risk. The retained outcomes provide local coverage only. No optional checks.

## Disposition

fixes-applied
