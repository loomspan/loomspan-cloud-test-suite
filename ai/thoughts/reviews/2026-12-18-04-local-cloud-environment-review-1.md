# Local authenticated Cloud code review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline. Main at 469201d already contains tickets 01–03. No staged changes. Reviewed unstaged CLOUD.md, README.md, suite/local.py and suite/runner.py with untracked suite/authenticated.py, suite/guestapi/main.go, tests/test_authenticated.py and the ticket 04 artifacts. Excluded tickets 05–06. Traced the locked CLI, candidate and package validation, VM isolation and cleanup, report verdict, qualification separation, issuer and Cloud startup and observation contracts. No sibling edits.

## Findings

### [P2] Identify unavailable and malformed release files

- Location in the original diff was `suite/local.py:585`.
- Selecting a well-formed checkout ID with no build report raised FileNotFoundError. Incomplete published metadata raised KeyError. Both reached the generic unexpected-error handler and obscured the missing prerequisite.
- The new test_unavailable_release reproduced unexpected-error with a temporary HOME. Map file absence to release-file-missing and malformed inputs to release-format without exposing paths or file contents.

### [P2] Include guest initialization in the cluster verdict

- Location in the original diff was `suite/local.py:634` and `suite/local.py:651`.
- Local verifies identity again and writes a private proxy after cluster verification. Failure here left cluster verified and tools blocked by itself. An omitted stage also cited itself as the blocker.
- The new lifetime cluster fault reproduced verified in place of guest-identity. Construct Local within the cluster action and explicitly fail the first omitted stage before marking dependent skips.

## Findings Resolved in This Context

Applied both changes and covered missing inputs, cluster failure, skipped dependents, omitted followup and cleanup. Rechecked the resulting changes against the full fixture, including rehearsal and qualification. Successful execution still performs the same identity checks in order. No remaining actionable findings.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1. Selected startup | Local.workloads and Fixture verify OCI identity, encrypted PVCs, schema, issuer and current engine Probe | GuestLive reports, component, manifest and selection tests | implemented |
| 2. Real identity and isolation | Guest client mints inside the guest, Session.proof and followup require matching identity and status | proof matrix and both reports show 401/401/201/200/404/200 | implemented |
| 3. Failure and freshness | Ordered stages, explicit gaps, health checks and fresh guest | selection, component, lifecycle faults and distinct live keys and clusters | implemented |
| 4. Same-run use only | Dedicated runner branch, invalidated session, no release credit, existing public checks retained | dispatch, callback lifetime, negative preflight, qualification and live owner followup | implemented |
| 5. Cleanup and confidentiality | VM journal ownership checks, guest-only key files, private HTTP transport, fixed evidence and documentation | interruption and cleanup faults, canary assertions, report inspection and absent journals | implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

Trusted sibling issuer source and trusted package pins as documented. No published release exists, so published selection uses controlled inputs.

## Verification Results

- FAIL before fixes — `python3 -m unittest tests.test_authenticated.Contracts.test_unavailable_release tests.test_authenticated.Contracts.test_authenticated_lifetime` reproduced both defects.
- PASS — `python3 -m unittest tests.test_authenticated -v` ran 10 with 1 skip.
- PASS — `python3 -m unittest tests.test_authenticated tests.test_local -v` ran 21 with 2 skips.
- PASS — `python3 -m unittest discover -v` ran 81 with 7 opt-in skips.
- PASS — `git diff --check`.
- NOT RUN again — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_authenticated.GuestLive -v`. The fixes cover diagnostic and failure accounting only. Independently inspected the two actual Step 4 reports 559ecba659fe02d774c5b4e107657af9 and 35fae58f599d13b7b86564ae0b44cb92. Both had the selected candidate, every stage passing, Goose 16, three encrypted mounts, console-mtls, fresh u1-sales creation, owner followup, no release credit, distinct clusters and signing fingerprints, destroyed cleanup and no remaining journal. No bearer, JWT or private-key markers found.

## Residual Risks and Optional Developer Checks

Guest timing was not remeasured after the diagnostic fixes. Hosted and connected testing, node promotion and network qualification remain outside scope. No optional checks.

## Disposition

`fixes-applied`
