# 04 Local authenticated Cloud Code Review — Cycle 2

## Scope and Repository State

Reviewed against main at 469201d. The three commits ahead of origin/main implement the prerequisite tickets. There were no staged changes. Reviewed unstaged CLOUD.md, README.md, suite/local.py and suite/runner.py plus untracked suite/authenticated.py, suite/guestapi/main.go, tests/test_authenticated.py and the ticket, research and plans for 04. Excluded other tickets and prior review records. Compared CLI locking, candidate selection, guest isolation, report completion, ownership checks, qualification and Cloud's issuer, startup, REST and engine observation behavior. Full 5-Step Pipeline remains appropriate for the trust and lifecycle boundaries.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1. Selected build and working services | Local.workloads checks indexes and platform content. Fixture checks schema, encrypted claim mounts, Pod identity and the backend event emitted after a credentialed Probe. | Selection, engine manifest, component tests and both guest reports show Goose 16 and an authenticated engine connection. | Implemented |
| 2. Identity and denial | Session.proof verifies 401 twice, then 201 and 200 with matching ID, namespace and existing flags. The nonowner receives 404 on the same resource the owner reads successfully. | API matrix rejects redirects, incorrect access, unavailable services and mismatched retries. Both guest reports show the expected sequence for u1-sales. | Implemented |
| 3. Failure and freshness | run_local blocks dependent stages and fails incomplete runs. Fixture checks the HTTPS key, migration state, restarts and stale or disconnected engines. | Missing files, bad pins and index, malformed schema, changed key and failed health checks are covered. The guest reports show distinct clusters and signing keys and fresh creates. | Implemented |
| 4. Scoped use | run_cloud dispatches separately. Fixture.followup checks health around owner access and callback and invalidates the session in finally. No gate update or installer promotion. | Dispatch, lifetime, local preflight and qualification tests pass. Both reports deny release credit. | Implemented |
| 5. Isolation and cleanup | Guest HTTP uses fixed Service IP space without redirects or inherited proxies. Minted tokens stay inside the guest. Destruction checks resource ownership and precedes final report persistence. CLOUD.md documents selection, callback and recovery. | Lifetime tests cover interruption, report and cleanup failure, callback error masking and expired access. Both reports recorded destruction and no corresponding journal remained. | Implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The synchronous consumer and sibling issuer checkout are trusted as documented. A successful console Probe establishes communication without attesting to publication or sustained streaming.

## Verification Results

- PASS — `python3 -m unittest tests.test_authenticated -v` — 10 discovered, one opt-in skip.
- PASS — `python3 -m unittest tests.test_authenticated tests.test_local -v` — 21 discovered, two opt-in skips.
- PASS — `python3 -m unittest discover -v` — 81 discovered, seven opt-in skips.
- PASS — `git diff --check`.
- PASS — Built the current issuer and guest client through Fixture.tools with temporary output and mocked guest transfer. Independently parsed private reports 559ecba659fe02d774c5b4e107657af9 and 35fae58f599d13b7b86564ae0b44cb92 for the candidate below. Both passed with no gaps or token or key markers.
- NOT RUN in this cycle — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_authenticated.GuestLive -v`. The two existing guest executions establish the successful integration and fresh-state requirements. Current failure handling was checked offline.

## Residual Risks and Optional Developer Checks

Fresh provisioning timing was not resampled. Published selection uses controlled inputs because there is no published release. No hosted or external verification was performed. No optional checks.

## Disposition

clean
