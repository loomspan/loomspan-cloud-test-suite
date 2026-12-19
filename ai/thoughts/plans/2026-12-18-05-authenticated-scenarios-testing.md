# Authenticated scenarios testing plan

## Change Summary
Verify shared application operations on a real local installation and a controlled connected adapter. Cover all four criteria in `2026-12-18-05-authenticated-scenarios.md`.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
|---|---|---|
| Identity | wrong provider, build or role | request log and pin assertions |
| Publication | stale success or ambiguous execution | receipt, version and result mismatch cases |
| Ownership | deleting another app or premature reuse | collision, asynchronous deletion and positive controls |
| Privacy | private failures reach reports | canary scans on disk and in diagnostics |
| Deployment | test-only engine hides broken integration | KVM with retained candidate |

## Existing Coverage and Environment Constraints
`tests/test_authenticated.py` covers sales proof, callback lifetime, cleanup and guest selection. `tests/test_cloud.py` covers installer boundaries. Use unittest, temporary private files, patched transports and the existing locked KVM opt-in. Offline discovery must skip all live work. KVM requires cached verified images, Docker, Go, sibling Cloud source, local candidate archives, disposable storage and /dev/kvm per CLOUD.md. No connected target authorized. No active design lens guardrails.

## Failing Test First
- Name `test_two_private_applications` in `tests/test_scenarios.py`
- Type offline unittest with stateful API double
- Arrange a sentinel and two packs keyed to distinct generated namespaces. Act through the same scenario entry point twice. Assert role-specific status, independent revision/request/version chains, returned values and only owned deletions.
- Before implementation the shared scenario entry point is missing. Run the focused test first and record that specific failure.

## Tests to Add or Update
All new cases below live in `tests/test_scenarios.py` unless specified.

### 1. test_two_private_applications
Use a fake matching Cloud wire fields, asserting ZIP payload and media type, explicit validation, selected and current revision, successful receipt lookup, serving and current checks around invocation, exact return and fresh rerun. Owner 200 and nonowner 404 must concern the same path. Fail on nonowner success or 401 in place of denial.

### 2. test_replacement_failures
Table-driven fake retains an older serving result. Inject stage error, unavailable validation, invalid engine report, missing variables, wrong revision, already_published, pending timeout, unknown outcome, failed or mismatched receipt, missing confirmation, wrong operation, non-serving, multiple current versions and drift during invoke. Reject stale success and prevent downstream requests after failures. Test pending then success, missing session, wrong result and lost invocation reply with no replay. Use bounded deterministic fake polling.

### 3. test_reset_ownership
Exercise collision 200, wrong namespace, ambiguous create, failure immediately after creation, cancellation, normal 202 then Deleting then 404, mismatched DELETE receipt, 401, lost owner control and timeout. Assert no unowned DELETE, no reuse after failed reset, closed handles, preserved initial failure and reset evidence. Verify unrelated owner and nonowner sentinels remain unchanged.

### 4. test_connected_selection
Run the same workflow via actual connected adapter against fake Target observations and patched HTTPSConnection. Assert expected release and installation match, write pin before DELETE, host, TLS context, role headers and bytes. Test missing private files or unavailable setup as unmet, incorrect allocation, shared target, changed identity, redirected request, duplicate credentials, token rotation and 401 as closed failures. No fallback or unapproved network requests. Confirm application rejection is distinct from unmet setup.

### 5. test_private_evidence
Exercise Report.finish and read saved JSON on success, application failure and failed reset. Seed private markers in tokens, malformed identifiers, bodies, invocation, exceptions and callback return. Scan output, command arguments, reasons and report files for leaks. Require safe operation outcomes, correlation IDs, selected build, nonzero failures and pending cleanup visibility. Extend `tests/test_authenticated.py` for guest JSON and ZIP stdin, malformed inputs, role selection and session expiry.

### 6. GuestLive
Reuse `tests/test_authenticated.py:GuestLive` environment gate, lock, private selection and sentinel. Run a real authenticated consumer, verify isolated VM before starting the synthetic service and validate local routing. Exercise the production engine and backend, distinct pack-derived outputs, owner and nonowner status, partial failure cleanup, rerun and sales preservation. Verify actual candidate evidence, no sensitive results in report, releaseCredit false, destruction and absent VM record. Keep an intentional failure separate from successful report assertions.

## Safe Verification Commands
- Focused `python3 -m unittest tests.test_scenarios -v`
- Related `python3 -m unittest tests.test_scenarios tests.test_authenticated tests.test_cloud tests.test_report -v`
- Full offline `python3 -m unittest discover -v` with live flags unset
- Required local integration `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_scenarios.GuestLive -v`
- Hygiene `git diff --check`

## Optional Developer Checks
None. Real Supabase and email delivery remain separate connected QA.

## Exit Criteria
- [x] Red test demonstrates missing shared operations before implementation.
- [x] Focused, related and offline suites pass without unintended live work.
- [x] Two local publications and exact results verified on selected images, unrelated state preserved and VM destroyed.
- [x] Controlled connected parity, credential rejection and stale publication failures pass.
- [x] Cleanup faults block reuse and sanitized reports retain actionable evidence.
- [x] Report skipped or blocked verification explicitly and never claim live connected coverage.

## Execution evidence

- Initial focused run failed with ModuleNotFoundError for suite.scenarios. Final focused, related and discovery runs passed with opt-in tests skipped. Discovery ran 89 tests including 8 skips.
- Initial KVM runs exposed the noexec mount and insufficient writer-drain budget. A superseded 180-second trial was interrupted during setup and destroyed once Framework's 15-minute grace was identified. See the implementation plan for the verified fixture configuration.
- GuestLive passed in 687 seconds on candidate 97b317593bfb96d9cce3ac693f3adca8. Report 30efda119529cefee759941a1cafbc24 recorded two completed resets, no gaps and destroyed VM. The separate negative report 4c25b6cb42cd4cc9b03b621885bc70e4 recorded the expected stage failure and completed reset. Connected coverage used controlled doubles only.
