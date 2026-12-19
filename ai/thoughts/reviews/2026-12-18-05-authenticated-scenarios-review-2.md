# 05 Authenticated scenarios Code Review — Cycle 2

## Scope and Repository State

Full 5-Step Pipeline. Reviewed the working tree against main at 99e2abb, the ticket's starting point. Its four commits ahead of origin/main predate this ticket. No staged changes. Inspected tracked documentation, ticket, guest client, local runner, authenticated fixture and tests, plus untracked research, plans, scenario module, tests and Go listener. Excluded the earlier review record. Traced Report.finish, caller lifecycle, lease and health checks, and Cloud status, denial and invocation semantics before comparing with the plans.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Independent workflows on selected images | Fixture.followup lends a scoped session. _Application.perform validates the same revision twice and checks the confirmed request and current version around one invocation. | GuestLive.test_publications checks candidate, distinct IDs and versions and two different pack-dependent results. test_two_private_applications checks request ordering. | Implemented |
| Private access and credentials | Guest client mints per request inside the VM. Connected tokens stay bound to roles. Status checks address the same app. | Guest proof, test_authenticated_proof, test_connected_selection and test_reset_ownership exercise invalid tokens, replacement, 401 and access loss. | Implemented |
| Connected selection and stale results | _Connected compares health with the expected identity, checks allocation, pins writes including deletion and validates Cloud's 404 envelope. Each attempt owns fresh publication state. | test_connected_selection uses controlled TLS and target doubles, including missing setup, gateway responses and drift. test_replacement_failures and test_polling_and_drift reject older or uncertain results. | Implemented |
| Reset, evidence and retries | Ownership requires new 201 and matching namespace. Finally polls deletion with a positive owner control. Ambiguous state blocks reuse. Report includes safe operations and hashed publication IDs. | test_reset_ownership, test_private_evidence, test_authenticated_lifetime and GuestLive check failures, redaction, unrelated state and teardown. | Implemented |
| Transport and guest constraints | Session.request passes ZIP bytes through stdin. Guest client disables redirects. Listener checks local routing. Five-second completion grace requires explicit guest consumer opt-in. | test_staging_transport, engine argument assertions and GuestLive cover both transport and isolated operation. | Implemented |

## Active Project Guardrails

None recorded in ai/thoughts/design-lens.md.

## Open Questions and Assumptions

The caller maintains exclusive connected allocation and supplies a stable control application. Cloud does not identify a publication in the invocation response, so exclusive access and pack-specific expected values matter.

## Verification Results

- PASS — `python3 -m unittest tests.test_authenticated tests.test_scenarios` — 18 tests, 2 skipped.
- PASS — `python3 -m unittest tests.test_scenarios tests.test_authenticated tests.test_cloud tests.test_report -v 2>&1 | tail -6` — 43 tests, 2 skipped.
- PASS — `python3 -m unittest discover -v 2>&1 | tail -8` — 89 tests, 8 opt-in skips.
- PASS — `git diff --check` and `gofmt -l suite/guestapi/main.go tests/fixtures/responses.go` — no diagnostics.
- PASS — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_scenarios.GuestLive -v` — 652 seconds. Report 3957a296f65be72e59719d22f16871e1 passed both scenarios with complete resets and destroyed guest. Separate intentional invalid-pack report c4cc3e923aaf7030e9269e02baa05740 failed as expected with complete reset.

## Residual Risks and Optional Developer Checks

The model service is synthetic inside the isolated guest. Connected testing used controlled doubles. Real provider credentials and email delivery remain outside scope. No optional developer checks.

## Disposition

clean
