# Local authenticated Cloud testing plan

## Change Summary

Prove that the authenticated case verifies a selected build inside an isolated guest and allows a follow-up only during that verified lifetime. Cover all five criteria in the companion implementation plan. No active design-lens guardrails are recorded.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Selection and dispatch | accidental connected target, altered release credit | routing and pin tests |
| Storage and readiness | unrelated encrypted claims or stale engine signals | component assertions and real guest |
| Authentication | false denial from unavailable service, reused credentials | exact HTTP sequence, fresh public keys |
| Lifecycle | escaped secrets, unsafe reuse or cleanup | fault injection and repeat run |

## Existing Coverage and Environment Constraints

README specifies Python unittest discovery. Reuse temporary HOME, private configs, mocks and guest opt-in from `tests/test_local.py`. Existing baseline, VM ownership, negative preflight and qualification tests remain regression evidence. Cloud Go component tests do not exercise this assembly. Offline tests must require no Docker, network or Cloud checkout. Published inputs are controlled because no published version exists.

Live execution requires CLOUD.md local prerequisites including Ubuntu x86_64, Docker socket, /dev/kvm, six CPUs, 9 GiB available memory, 36 GiB disk including WSL backing, trusted sibling Cloud platform with pinned Go toolchain, public build dependencies/images and the retained candidate from ad6619c. Use only disposable suite virtual disks. No hosted credentials, existing cluster, host disk, connected target or external test receiver.

## Failing Test First
- Name: `test_authenticated_dispatch`
- Type: CLI unit
- Location: `tests/test_authenticated.py`
- Arrange/Act/Assert: isolate HOME, mock run_cloud, invoke main with cloud authenticated and a private config, assert exact case/config reach the runner and its status propagates.
- Expected pre-fix failure: argparse exits 2 because CLOUD lacks authenticated.

## Tests to Add or Update

### 1. `test_authenticated_dispatch` and selection cases
- Type: unittest CLI and runner
- Location: `tests/test_authenticated.py`
- Proves: AC1,3,4. Test actual routing separately with connected workflow and qualify patched to fail if reached. Require build evidence and local-only scope.
- Inputs/fixture: checkout receipt and controlled published selection with both pinned archives.
- Doubles or boundary isolation: temporary private files, mock release loading and guest commands at boundaries.
- Edge cases: site keys, missing archive, bad checksum, incompatible architecture or index, missing issuer tool. Never fall back or invoke consumer. Preserve local and qualify gaps.

### 2. `test_component_readiness`
- Type: table-driven component tests
- Location: `tests/test_authenticated.py`
- Proves: AC1,3. Assert Never images, restricted guard and revision, matching identities, secret projections, verify-full, issuer-only trust, encrypted claims attached to actual workloads and migration checks.
- Inputs/fixture: sanitized Pod, PVC, Longhorn, schema and engine event records.
- Doubles or boundary isolation: intercept guest operations and timeouts. Exercise production validators.
- Edge cases: unencrypted or mismatched mount, failed migration, ready backend with bad issuer CA or unavailable JWKS, absent service, stale UID/IP, later disconnect or restart. Require specific failing stage and blocked dependency reason.

### 3. `test_authenticated_proof`
- Type: HTTP contract unit
- Location: `tests/test_authenticated.py`
- Proves: AC2,4. Assert missing and invalid POST 401, signed owner 201 then 200 with identical applicationId and namespace and correct existing flags, nonowner status 404 and follow-up owner status 200 on that same resource.
- Inputs/fixture: valid slug, synthetic token markers, sanitized Cloud JSON.
- Doubles or boundary isolation: stub mint and HTTP exchange without opening sockets.
- Edge cases: swapped users, redirects, 503, malformed success, mismatched identity, duplicate 201, denied owner or successful nonowner all fail. No fallback.

### 4. `test_authenticated_lifetime`
- Type: orchestration and persistence unit
- Location: `tests/test_authenticated.py`
- Proves: AC3–5. Consumer runs once after proof and before destruction. On failure or interruption, invalidate context, remove owned resources, preserve unrelated sentinel and fail run. Verify failed destroy remains retryable.
- Inputs/fixture: fake VM, private report, sentinel credentials and exception strings.
- Doubles or boundary isolation: inject setup, callback, report and teardown faults including KeyboardInterrupt. Capture output, argv, journal and saved report.
- Edge cases: missing required step cannot pass via skips. No secret markers, PEM keys, raw payloads or bearer tokens in captured evidence or command arguments.

### 5. `GuestLive.test_authenticated`
- Type: opt-in KVM integration
- Location: `tests/test_authenticated.py`
- Proves: AC1–5. Run locked runner twice sequentially, verify selected build and component evidence, authenticated engine, exact API outcomes and subsequent access, zero exit and destroyed journal each time.
- Inputs/fixture: retained checkout config mode 0600, same slug each run, sentinel KUBECONFIG.
- Doubles or boundary isolation: real guest and application components. Compare public signing key fingerprints and cluster IDs, verify host sentinel unchanged and scoped resources removed.
- Edge cases: both creates must be fresh 201, fingerprints differ, reports contain no private material or release credit. Disabled by default.

## Safe Verification Commands
- Focused: `python3 -m unittest tests.test_authenticated -v`
- Related suite: `python3 -m unittest tests.test_authenticated tests.test_local -v`
- Full safe suite: `python3 -m unittest discover -v` with live flags unset.
- Required isolated integration: `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_authenticated.GuestLive -v`. Confirm actual execution, not a skip.

## Optional Developer Checks
- None.

## Exit Criteria
- [x] Red dispatch test fails for missing case before implementation.
- [x] New and existing offline tests pass including failure and isolation cases.
- [x] Both checkout guest runs pass with fresh identities of the cluster and keys, clean application data and verified cleanup.
- [x] All five criteria have executable evidence and documentation matches invocation and recovery.
- [x] Routine tests perform no live operations. Report any unrun checks explicitly and claim no hosted or release credit.

## Implementation verification

- Initial python3 -m unittest tests.test_authenticated -v failed at CLI argument parsing with SystemExit 2 for the missing case. Final focused, related and discovery runs passed with 9, 20 and 80 tests respectively, including 1, 2 and 7 opt-in skips.
- An interrupted first guest was destroyed. A subsequent run stopped at issuer verification and correctly blocked the remaining stages. Its HTTPS certificate verified, but Debian mounts /run with noexec. The client now runs from /usr/local/bin in the disposable VM.
- The required opt-in command above passed both guests in 1258 seconds. Private report IDs 559ecba659fe02d774c5b4e107657af9 and 35fae58f599d13b7b86564ae0b44cb92 show Goose 16, three encrypted mounts, Engine Console Probe and 401/401/201/200/404/200 for u1-sales. Distinct cluster IDs and public key fingerprints, unchanged kubeconfig sentinel, successful teardown and absent journals were asserted. No hosted, installer or network release credit. Published selection used controlled inputs only.
