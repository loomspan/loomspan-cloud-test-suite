# Outbound network qualification code review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline on main at 1286c77. The two commits ahead of origin/main implement earlier tickets. Reviewed the working tree against HEAD, including new untracked modules and tests, the ticket edits, plans, research and documentation. No staged changes. Traced CLI dispatch, candidate selection, private report persistence, guest teardown, target pinning, HTTP publication and installer workflows. The supplied ticket edits are preserved.

## Findings

No open findings after fixes.

## Findings Resolved in This Context

### [P1] Corroborate replacement and placement against restored health

At `suite/qualification.py:438` the original pod could survive a claimed replacement. The multi-node double also never actually moved the engine. The new replacement test reproduced verified credit for an unchanged pod. Compare the digest and move destination with the independently read workload before granting credit. The positive double now changes the observed workload.

### [P1] Reject incomplete installation evidence

At `suite/installer_checks.py:14` the original importer accepted a successful compose report after deletion of storage or backend identity. The reuse test reproduced both omissions. Validate installation, storage, workload and inventory identities at each applicable phase. At `suite/installer_checks.py:152` reject an incompatible worker architecture before site access and verify the joined node in stored reports. The architecture test verifies zero operator calls.

### [P1] Prioritize per-node private delivery

At `suite/qualification.py:209` a private connection reported inside eligible-node observations with an invalid envelope produced a generic failure and no incident. The node delivery test demonstrated the missing incident. Inspect per-node private and NFS signals before validating the envelope and persist the affected path before release.

### [P2] Exclude guard-reserved public destinations and retain timeout proof

At `suite/qualification.py:258` a correlated exchange at 168.63.129.16 passed public address validation despite the packaged guard's special exclusions. The excluded receiver regression reproduced this with controlled data. Reject additional special ranges and port 2049 for public probes. At `suite/qualification.py:250` retain the validated drop attempt in serialized denial evidence so a timeout remains auditable.

## Acceptance-Criteria and Plan Conformance

| Criterion | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1 Private | matrix, evaluate, guest_checks.sockets, fixture.go | Matrix mutations, isolated receiver correlation, retained guest | Implemented |
| 2 Public | DNS, address, port and challenge checks | Excluded public receiver, matrix and sharing tests | Implemented |
| 3 Platform | PLATFORM, paired stages, Application.publish, post-transition health | Healthy sharing, multi-node transitions, stage mutations | Implemented |
| 4 Enforcement | Source/form combinations, translation and enabled client links | Matrix, missing links, healthy controlled run | Implemented |
| 5 Startup | FAULTS, quiet, first, guest launcher diagnostics | Controlled faults, replacement regression, guest report | Implemented |
| 6 Operability | Node observations, privileges, family rejection and installer workflows | Matrix, CloudTests, worker and reuse regressions | Implemented |
| Build and scope | Target inventory, health, authorization and exclusive claims | Refusal, scope, profile and owner changes | Implemented |
| Evidence and summaries | initialize, compare, verified, report.save | CLI, incomplete and simulated, interruption | Implemented |
| Compatible reuse | installer_checks.validate and child runner | Mutated reports, fallback and zero repeat calls | Implemented |
| Incident stop | incident and guest receiver observations | Auth rejection, receiver delivery and eligible node | Implemented |

## Active Project Guardrails

None recorded. The review stayed within controlled inputs and retained local evidence.

## Open Questions and Assumptions

The designated operator is a trusted site dependency as documented in CLOUD.md. It must implement real measurements, exclusive ownership and restoration. No live site was supplied.

## Verification Results

- PASS — `python3 -m unittest tests.test_qualification -v` ran 11 original tests.
- FAIL — `python3 -m unittest tests.test_qualification -q` reproduced the four issues above before fixes.
- PASS — `python3 -m unittest tests.test_qualification tests.test_cloud -q` ran 33 tests after fixes.
- PASS — `python3 -m unittest discover -v` ran 69 tests with six opt-in skips.
- PASS — `python3 -m unittest tests.test_cloud.CloudTests.test_maintenance -v` and `python3 -m unittest discover -q` after final maintenance checks, 69 discovered with six skips.
- PASS — `git diff --check`.
- NOT RUN — Docker and KVM live tests in this review. Changes were confined to integration evidence, documentation and controlled tests. Inspected the retained guest report 18f737e70ec0c0ff4f92dc94a958d965 for candidate 97b317593bfb96d9cce3ac693f3adca8. It records 18 passing steps, destroyed cleanup and four bracketed TCP/UDP observations with no protected delivery. Auth, public control, node verification, initialization and smoke remain gaps.

## Residual Risks and Optional Developer Checks

All six gates remain open. No external target or designated installation was exercised. The controlled operator and guest observations cannot establish release behavior.

## Disposition

fixes-applied. A fresh independent review is required.
