# Disposable K3s environments code review — Cycle 3

## Scope and Repository State

Reviewed main at d985584, with no staged changes. Inspected the working README and ticket 01, untracked ignore rules, suite modules, tests, research and both plans. Excluded unrelated edits to tickets 02 and 03. The archived runner has no call path from the new CLI. The Full 5-Step Pipeline fits the privileged lifecycle and shared target ownership changes.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1. Local topology and placement | Docker socket pinned, in-node kubectl, observed Ready node and pod UIDs | Lifecycle default and two nodes, live reuse and host config fingerprint | Implemented |
| 2. Selection and prerequisites | runner.select and execute resolve dependencies and check capacity | Runner selection, failed setup and fresh and dedicated cases | Implemented |
| 3. Reset and repeat | fixtures.exercise checks a fresh challenge and reset confirms deletion | stale readback rejection, live group and independent rerun | Implemented |
| 4. Existing target | attach verifies expected UIDs, run rejects named disruption before execution | attach mutation audit and live alias | Implemented |
| 5. Unsafe reuse | status and alias checks, running container and Ready checks, ownership labels and UID preconditions | stopped worker, dirty alias, replaced object and foreign sentinel tests | Implemented |
| 6. Isolation and failure | separate dedicated batch, blocked descendants, finally cleanup | live disposable and setup failure, mixed batch offline | Implemented |
| 7. Recovery | flock, pre-create journal, exact resource checks before removal by ID, retention flag | interrupt and retry, replacement, cleanup error, live interrupted destroy | Implemented |
| 8. Evidence | atomic private reports, controlled reasons and selected identity fields only | Evidence canaries and statuses, live full report | Implemented |
| 9. Operations | README covers privileges, resources, recovery and isolation. State defaults to user home | CLI help, ignore checks and Git inventory | Implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The documented trusted local daemon and exclusive use of attached fixtures are required. The per-user lock cannot coordinate other users.

## Verification Results

Ubuntu commands from the checkout

- PASS — `python3 -m unittest tests.test_environment -v` — 6 tests.
- PASS — `python3 -m unittest tests.test_runner tests.test_report -v` — 13 tests.
- PASS — `python3 -m unittest discover -v` — 19 passed and 4 opt-in cases skipped.
- PASS — `python3 -m suite --help`
- PASS — `git diff --check`
- PASS — `git status --short`
- PASS — `git check-ignore -v .suite/reports/run.json kubeconfig .env`
- PASS — `python3 -c "from suite.docker import preflight; preflight()"` — both images cached.
- PASS — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` — all four passed.
- PASS — `docker --host=unix:///var/run/docker.sock container ls -aq --filter label=loomspan.suite && docker --host=unix:///var/run/docker.sock network ls -q --filter label=loomspan.suite` — no remaining suite containers or networks.

## Residual Risks and Optional Developer Checks

Live attachment used a newly provisioned fixture only. Interruption was injected at cleanup and simulated offline during creation and execution. Abrupt process death can require the documented manual retry. No optional checks.

## Disposition

clean
