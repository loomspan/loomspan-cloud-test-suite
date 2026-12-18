# Run scenarios on disposable or reusable K3s environments — Code Review Cycle 1

## Scope and Repository State

main and origin/main at d985584, no staged changes. Reviewed the working README, ticket 01, untracked ignore rules, research, plans, suite and tests. Excluded unrelated edits to tickets 02 and 03. Full 5-Step Pipeline applies to privileged resource ownership, persistence and teardown.

## Findings

### [P1] Block reuse through other names after failed cleanup
- Location: `suite/environment.py:80` (attach) and `suite/environment.py:147` (verify), final line numbers.
- Scenario: Attach an alias to a healthy owned lab, run data through the alias and fail its object deletion. Select the original lab or attach a new name.
- Impact: A subsequent run could proceed on the same cluster while unverified data remained, violating AC5.
- Evidence: The focused regression test initially failed because the original name verified successfully. The existing status gate only considered the selected journal.
- Fix: Under the existing per-user lock, check other local journals for the same cluster UID on attachment and ordinary verification. Permit verified scoped recovery through the dirty journal.

## Findings Resolved in This Context

Added the cluster check, regression test for both routes and recovery guidance. Rechecked the complete change including identity checks, UID preconditions, Docker ID/label recovery, private reporting and command boundaries. No remaining actionable findings.

## Acceptance-Criteria and Plan Conformance

| Criterion | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1 topology and host isolation | environment.provision, docker.observe, fixtures.exercise | Lifecycle and Live default, reuse and host fingerprint | implemented |
| 2 selection and prerequisites | runner.select and execute | selection, failed setup, missing | implemented |
| 3 reset and rerun | fresh challenges, owned and reset | stale data and live reuse | implemented |
| 4 attachment | Environment.attach, runner.run | attach and live sentinel | implemented |
| 5 reject unsafe reuse | verify, check_aliases and UID delete preconditions | replacement, dirty alias, dirty reset | implemented |
| 6 dedicated and failure cleanup | runner batches and finally | disposable and setup failure | implemented |
| 7 interruption and recovery | persisted inventory, reverse removal | interrupted create, destroy retry and retention | implemented |
| 8 evidence | Report, reason and structured step events | Evidence status, permissions, canaries | implemented |
| 9 operations | README, .gitignore | CLI and ignore checks | implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

Trusted local Docker daemon and coordinated exclusive use with an external fixture owner, as documented. Alias checking is per suite home.

## Verification Results

- FAIL then PASS — `python3 -m unittest tests.test_runner.Runner.test_dirty_alias_blocks_cluster_reuse -v` — reproduced before fix, passed after.
- PASS — `python3 -m unittest discover -v` — 18 passed, four gated live cases skipped.
- PASS — `python3 -m suite --help`
- PASS — `git diff --check`
- PASS — `git check-ignore -v .loomspan-suite/reports/run.json kubeconfig .env`
- PASS — `git status --short`
- PASS — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` — all four passed in 139.7s. Inspected the full run report and confirmed separate cluster identities, placement and both cleanup results.
- PASS — `docker --host=unix:///var/run/docker.sock container ls -aq --no-trunc --filter label=loomspan.suite && docker --host=unix:///var/run/docker.sock network ls -q --no-trunc --filter label=loomspan.suite` — empty inventories.

## Residual Risks and Optional Developer Checks

Privileged Docker requires a trusted host. The lock cannot coordinate independent users. No additional developer checks.

## Disposition

fixes-applied
