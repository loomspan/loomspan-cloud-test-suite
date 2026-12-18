# Outbound network qualification Code Review — Cycle 2

## Scope and Repository State

Full 5-Step Pipeline against main 1286c77. No staged changes. Reviewed the
tracked CLI, Cloud, rehearsal, local, tests and documentation changes and
untracked qualification modules, Go fixture, tests, research and plans.
Preserved the developer's ticket edits. Traced private configuration and
release selection through claim, application publication, operator activity,
observation checks, installer reuse, incident handling, report and cleanup.

## Findings

### [P1] Compare the same ingress endpoint for both callers

- Location `suite/qualification.py:287`
- Different requested addresses with independent coherent translations to the
  same backend received verified credit. This can hide different ingress paths
  in the extension versus external comparison.
- The new paired-address regression returned verified before the fix.
- Require both requested and final address references to agree.

### [P2] Validate the slot's ingress mode before inspecting an installation

- Location `suite/qualification.py:360`
- A healthy allocation marked public could specify a .localhost hostname.
  The local callback could run on a nonlocal hostname before local-hostname
  validation. This misclassifies the scope of observations.
- The new regression recorded inspect and handler calls with inconsistent
  settings, even reaching claim on a matching installation.
- Validate public DNS shape and ingress mode for healthy slots and require
  local ingress with .localhost for local slots before site access.

## Findings Resolved in This Context

Both fixes are in place with controlled regressions and operator documentation.
Rechecked the resulting changes, including compatibility of the shared
public-control predicate with existing installer and attach behavior.
No unresolved actionable findings.

## Acceptance-Criteria and Plan Conformance

| Criterion | Implementation | Evidence | Result |
| --- | --- | --- | --- |
| Private isolation | matrix, evaluate, guest sockets | destination matrix, dead control, receiver and auth incident tests | Implemented |
| Public | approved DNS, address exclusions, receiver and nonce correlation | excluded receiver and matrix mutations | Implemented |
| Platform | Application.publish, paired routes, identity, retention, Longhorn and downtime assertions | healthy sharing, paired regression, transition and matrix tests | Implemented |
| Enforcement | source and form cross product, translation, client links | matrix and missing link mutations | Implemented |
| Startup | launcher, process windows, controller and restored pod checks | fault allocations, replacement drift, matrix tests | Implemented |
| Operability | eligible nodes, privilege and family assertions, installer runner and validator | workflow tests, negative matrix and architecture tests | Implemented |
| Safety and evidence | target pinning, slots, full build, claim, sanitized reports, pending credit, finally release | scope, ownership drift, simulation, interruption, stop and reuse regressions | Implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The designated operator must independently measure the requested observations
and enforce ownership throughout operations as specified in CLOUD.md.

## Verification Results

- FAIL before fixes — `python3 -m unittest tests.test_qualification.QualificationTests.test_ingress_scope_before_site_access tests.test_qualification.QualificationTests.test_paired_ingress_must_compare_same_address` reproduced both findings.
- PASS — `python3 -m unittest tests.test_qualification -v` (17).
- PASS — `python3 -m unittest tests.test_cloud tests.test_local tests.test_runner tests.test_report -v` (43 with one opt-in skip).
- PASS — `python3 -m unittest discover -v` (71 with six opt-in skips).
- PASS — `git diff --check HEAD` and `gofmt -l suite/fixture.go` (no output).
- NOT RUN — Docker and KVM opt-in suites in this cycle. Changes only affect
  designated site validation. Checked retained guest evidence 18f737e70ec0c0ff4f92dc94a958d965
  for the selected candidate, isolated scope, unmet external requirements and cleanup.
- NOT RUN — live designated integration, outside authorized scope.

## Residual Risks and Optional Developer Checks

All six release gates remain open pending installed evidence including real
external tests. No optional developer checks.

## Disposition

fixes-applied. A fresh independent review is required.
