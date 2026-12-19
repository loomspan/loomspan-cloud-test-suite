# Local Cloud regressions Code Review — Cycle 1

## Scope and Repository State

Reviewed main against pre-ticket HEAD 8dc0880. The five commits ahead of origin/main predate this ticket. No staged changes. Reviewed the unstaged README, CLOUD guide, CLI, runner, local, authenticated and scenario code and authenticated tests, plus untracked research, both plans, regressions module, Java fixture and regression tests. Traced the private guest client, VM checks, launch script, receiver, reporting and connected adapter. The Full 5-Step Pipeline covers the lifecycle and authorization changes.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Create, publish, update, reject and invoke | Scenarios.application scopes ownership. RegressionConfiguration and regressions.publication compare an unpredictable input with the configured release, validate the failed request and require one current version. | test_publication faults and both guest reports show A/B/B with 422 on the third publish. | Implemented |
| Access and scoped deletion | membership brackets Manager access with privacy checks. reset polls for absence then reads the control. | test_membership, test_reset_ownership and both guest sequences show 404/204/200/204/404 then deletion and readable control. | Implemented |
| Guarded replacement and automatic restoration | Fixture.replace verifies run, VM, launcher and identity before deletion. It reuses the launch spec, checks encrypted bindings, issuer and stable pods, then requires a new Console identity. Only status is polled before the single restore invocation. | test_recovery, test_manifest, test_fixture_pins_and_scanning and test_publication cover refusal, drift and wrong first output. Both guests changed Pod and instance and matched B after restore. | Implemented |
| Protected network and incident handling | Fixture.actions uses guest_checks.sockets for network. run_local stops on incident and destroys the VM. | test_network and test_selection exercise controls, late delivery and blocked cases. Four complete captures per guest. Public control remains a gap. | Implemented |
| Repeatable selection, attribution and cleanup | CLI and runner restrict selectors. run_local records build, checks, scoped applications, gaps and cleanup. Operations retain fixed labels and identifier digests. | test_selection and test_selected_actions repeat all selectors offline. Two saved full runs have distinct clusters and six unique app IDs with complete resets and destroyed guests. | Implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The sibling compile input is trusted as documented. The fixture changes the runtime classpath and its digest is separate from the engine image.

## Verification Results

- PASS — `python3 -m unittest tests.test_regressions.Tests -v` — eight focused tests.
- PASS — `python3 -m unittest discover -v 2>&1 | tail -12` — unittest reported 98 tests, nine opt-in skips, no failures.
- PASS — `git diff --check`.
- PASS — `python3 -c "from suite.regressions import *; from tempfile import TemporaryDirectory; t=TemporaryDirectory(); print(digest(compile_fixture(Path(t.name))),digest(WRAPPER.encode()))"` — actual JDK compilation reproduced both guest fixture and wrapper digests.
- PASS — `jq -c ".environments[] | [.steps[0].evidence.checkout.commit,.steps[13].evidence.fixture,.checks,.cleanup]" ~/.loomspan-suite/reports/{2881a1ed4620eb81e66be5befae56688,658a7dd873ad953fbde703337e747c8c}.json` — both reports identify ad6619c and all four checks passed. Also inspected operation histories, publication outcomes, replacement, connected gaps and captures for candidate 97b317593bfb96d9cce3ac693f3adca8.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_regressions.GuestLive -v` — no third or fourth guest provisioned in review. Two actual full runs were available for inspection and no implementation changed during review.

## Residual Risks and Optional Developer Checks

The live evidence covers this retained checkout and full selection. Selector variations have offline coverage. The isolated probe cannot establish extension egress, hosted Supabase, email or public connectivity. No release credit or optional checks.

## Disposition

- `clean`
