# 08 — Diagnose failed installations and resume safely — Code Review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline. Reviewed working tree on main against Ticket 07 HEAD 218717e, seven commits ahead of origin/main. No staged changes. Included tracked README.md, CLOUD.md and suite/{runner,local,local_install,cloud}.py plus untracked local_retry.py, retry_proxy.py, tests/test_local_retry.py and 08 ticket, research and plans. Excluded pending tickets 09–12. No sibling modifications.

## Findings

No actionable findings remain.

## Findings Resolved in This Context

### [P2] Reject database diagnostics containing credentials
- Location: `suite/local_retry.py:373` in pending_backend.
- Scenario: A valid database startup reason accompanied by a line containing a PostgreSQL password passed the substring test.
- Impact: The suite could approve an unsafe operator log even though reports omitted the raw text.
- Evidence: test_pending_backend failed before the fix with Error not raised. It now checks raw and base64 canaries alongside matching fault evidence.
- Fix: Keep original and injected password values private, check both representations throughout the current Pod log and emit only database-secret-disclosure on a match.

### [P2] Attribute an unexpected installer prompt to the Cloud contract
- Location: `suite/local_retry.py:85` and observe_action.
- Scenario: Asking for a password during rejected preflight or checkpoint resume raised the shared PTY Error before diagnostic classification.
- Impact: A Cloud prompt contract violation appeared as a suite or environment problem.
- Evidence: test_unexpected_prompt_origin failed with suite-or-environment for simulated network preflight. test_interrupt separately exercises the PTY refusal.
- Fix: Translate only unexpected-prompt at the retry terminal boundary to Contract. Keep process and fixture errors distinct. No shared prompt behavior changed.

### [P3] Distinguish a kubectl read deadline from other command errors
- Location: `suite/local_retry.py:98` in diagnostic.
- Scenario: The database run requires a deployment timeout. A kubectl read deadline previously had the same reason code as every other kubectl error.
- Impact: A timing-sensitive failure could not be distinguished from a permission or command failure after discarding raw logs.
- Evidence: test_fault_evidence reproduced the loss of specificity. Cloud rollout.go checks context after requireObject but propagates errors from listObjects and guardInventory directly.
- Fix: Give the exact unexpected get deadline its own safe reason. Continue failing this case. No deadline or readiness condition was relaxed.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Reproduce and diagnose independently | selection_from, stages, diagnostic, quota_denied, pending_backend and ADVICE separate actual installer observations, supporting evidence and suite guidance | dispatch, invalid selection, fault evidence, pending backend, prompt attribution and nine retained reports | implemented |
| Durable interruption and adoption | retry_proxy holds successful mutation replies, terminal verifies process-group kill, snapshot and preservation compare checkpoint order, actual UIDs, inputs and credential bytes | interrupt, preservation, foreign checkpoint and both interrupted and partial guests with two checkpoints and authenticated A | implemented |
| Correct five prerequisites and protect installation | inventory and pin, verified repromotion, UID-tested database restoration and quota removal, closed-input Reconcile, installed inspection and storage enumeration | negative evidence and guard tests, missing-issuer, network, storage and both database guests | implemented |
| Preserve confirmed data and reject conflict | exercise compares history receipt, health and fresh echo. Conflict verifies complete object equality and refuses without continuing | repeat receipt test, two A matches in repeat and unchanged unowned Secret in conflict | implemented |
| Safe cleanup and reporting | fault saves evidence before finally, run_local blocks remaining stages and destroys the VM. Private PTY and allowlisted reporting | cleanup interruption, failed restoration, stale identity, unreachable environment and destroyed guests | implemented |

## Active Project Guardrails

None recorded in design-lens.md. Guest-only VM checks, restricted checkout config, UID preconditions, TLS, guarded promotion, default local-install paths and no release credit remain intact.

## Open Questions and Assumptions

None.

## Verification Results

- PASS — `git diff --check HEAD`
- FAIL before fixes — `python3 -m unittest tests.test_local_retry.Retry.test_pending_backend tests.test_local_retry.Retry.test_unexpected_prompt_origin` reproduced both defects.
- PASS after fixes — `python3 -m unittest tests.test_local_retry -q` ran 20 with 9 gated skips.
- PASS after fixes — `python3 -m unittest discover -q` ran 128 with 19 gated skips.
- PASS — inspected the nine private reports referenced by the testing plan with the command below. Each used the specified checkout candidate, passed with no gaps, and destroyed the guest. All eight successful installations completed reset and authenticated invocation. The conflict guest stopped after refusal.

```sh
tail -9 ai/thoughts/plans/*08*testing.md | while read a b c id; do jq -c '[.status, (.environments[] | [.case,.steps[0].evidence.candidate,.cleanup,.gaps,.expectedFault,.restoration,.repeat,.steps[-1].reset,[.steps[-1].operations[]? | .matched]])]' ~/.loomspan-suite/reports/$id.json; done
```

- FAIL before diagnostic refinement — `python3 -m unittest tests.test_local_retry.Retry.test_fault_evidence` reproduced generic kubectl classification.
- FAIL — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_retry.GuestLive.test_database_offline tests.test_local_retry.GuestLive.test_invalid_credentials -v` passed database-offline (ce15c20897458e11d6b089e1e8ba1142). Invalid credentials (6c202358b52c2f2f975043c7b954dd98) returned unexpected-kubectl-error. The suite blocked retry, verified restoration and destroyed the VM. No raw output retained. The exact command error is unknown and cannot be attributed definitively to the rollout deadline.
- PASS — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_retry.GuestLive.test_invalid_credentials -v` on a fresh guest (fa3ad03fcdb8ff92597ba8db0514180f). The repeat did not reproduce the unexpected error.

## Residual Risks and Optional Developer Checks

A future rollout may hit the unexpected kubectl result again. Keep that evidence separate and do not count it as a database fault. The full matrix and shared installer guests were not repeated in this review. The new checks affect database logs and forbidden prompt classification only. Successful PTY behavior is unchanged. Single-node disconnected evidence does not establish connected or multi-node behavior. No manual checks required.

## Disposition

fixes-applied
