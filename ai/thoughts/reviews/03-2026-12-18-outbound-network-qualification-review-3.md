# Outbound network qualification code review — Cycle 3

## Scope and Repository State

Reviewed the Full 5-Step Pipeline working tree against main at 1286c77. The two commits ahead of origin/main supply the earlier environment and installer work. The index was empty. Inspected tracked changes, new qualification modules, guest fixture, tests, README and CLOUD guidance, and the supplied ticket, research and plans. Preserved the developer's ticket edits and excluded earlier review documents.

Traced CLI dispatch through locking, release selection, guest and site boundaries, the application API, installer workflows, persisted evidence and cleanup. Checked Cloud guard profile exclusions, rules and probe semantics against the sibling source. Considered replay, accidental external access, mismatched builds, interrupted operations, disclosure, timeouts and incorrect credit for incomplete captures.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Private isolation | qualification.matrix and evaluate require both protocols, path and family, control nonce, correlated stages and timeout drop evidence. guest_checks.sockets brackets fixed guest attempts. | Matrix mutations, stop-before-cleanup, local receiver tests and retained guest capture | Implemented |
| Public connectivity | evaluate checks DNS, exclusions, receiver digest, protocol, port, echo and nonce. | Excluded receiver and independent DNS, port and payload mutations | Implemented |
| Platform | PLATFORM, paired ingress stages, Application.publish, volume and pod comparisons, CronJob ownership | Healthy sharing, paired-address disagreement, retention and trace mutations, relocation | Implemented |
| Consistent enforcement | Matrix covers five sources and three forms, translation, engine image and enabled client evidence. | Independent form, link and destination mutations | Implemented |
| Startup and recovery | Fault stages, process controls, quiet capture, controller state, first invocation and placement checks, final Target.health | Controlled multi-node transitions, unobserved replacement refusal, packaged launcher guest evidence | Implemented |
| Operability | Per-node controls, privilege fields, family diagnostics and installer_checks for eight workflows on each architecture | Matrix and architecture refusal, Cloud workflow tests with validator, guest privileges | Implemented |
| Identity and safety | candidate.select, Target.pin, inventory, health, dedicated purpose, owner and lease checks | Scope, refusal, changed owner and profile, interruption and multi-node tests | Implemented |
| Reports and reuse | initialize creates 191 outstanding rows. operate defers credit until health and release. installer validates private prior records and runs uncovered workflows. | Six summaries, simulation, incomplete control, cleanup failure and reuse with zero repeated calls plus fallback | Implemented |
| Incident precedence | Target.site observes delivery before envelope checks. Guest and site save and stop on delivery. | Authentication rejection, receiver-only and per-node delivery with incomplete context | Implemented |

## Active Project Guardrails

None recorded in the design lens. Review used Ubuntu-native tools and controlled inputs.

## Open Questions and Assumptions

The documented trusted operator owns and measures the authorized fixtures. Installer reuse depends on immutable private source reports and independently supplied conditions. Controlled tests establish the suite behavior within that boundary.

## Verification Results

- PASS — `python3 -m unittest tests.test_qualification -v` — 17 tests.
- PASS — `python3 -m unittest tests.test_cloud tests.test_local tests.test_runner tests.test_report -v` — 43 tests with one opt-in skip.
- PASS — `python3 -m unittest discover -v` — 71 tests with six opt-in skips.
- PASS — `go vet suite/fixture.go` and `gofmt -l suite/fixture.go` — no diagnostics or formatting differences.
- PASS — `git diff --check` and `git diff --cached --check`.
- NOT RUN — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v`, `LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live_cloud -v` and `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` — no guest or provisioning edits in this review. Inspected the saved qualification evidence directly and exercised the current orchestration with controlled inputs.

## Residual Risks and Optional Developer Checks

Report 18f737e70ec0c0ff4f92dc94a958d965 names the selected candidate, 18 passed local steps, destroyed guest and five gaps covering auth, public control, node verification, initialization and smoke. TCP timed out and UDP was denied at both ports with both controls received and no protected receipt. All six gate summaries retain their installed checks. No designated integration or external receivers were used. Real observations across both topologies, architectures and authorized public paths remain release blockers.

## Disposition

- `clean`
