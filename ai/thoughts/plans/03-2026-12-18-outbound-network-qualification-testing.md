# Outbound network qualification testing plan

## Change Summary

Verify the new qualification workflow from selection through serialized six-gate reports. Suite completion requires implemented paths, successful available local checks, controlled integration coverage and clean independent review. Live Cloud qualification is a separate release decision.

## Impacted Areas and Risks

| Category | Risk | Planned evidence |
| --- | --- | --- |
| Safety | Unauthorized external action or shared disruption | Assert zero calls before authorization and verify cleanup ordering |
| Coverage | Missing observations silently earn credit | Independent expected matrix and mutated observations |
| Identity | Reuse across incompatible installations | Per-field mismatches and action counts |
| Reporting | Secrets or suppressed private delivery | Serialized report inspection and early stop tests |

## Existing Coverage and Environment Constraints

The repository uses standard-library unittest. Reuse controlled configuration, process and HTTPS doubles from `tests/test_cloud.py`, guest isolation and sentinel patterns from `tests/test_local.py`, and temporary private report roots. Default discovery must need no credentials, Docker, live network or operator. Live local tests require WSL2, designated local Docker, cached fixtures and candidate, KVM and capacity per CLOUD.md. The retained guest report is partial historical evidence. No designated integration site or external receivers are authorized for this run. No active design guardrails.

## Failing Test First

- Name — `test_qualify_local_reports_six_gates`
- Type and location — CLI regression in `tests/test_qualification.py`
- Arrange/Act/Assert — supply private local checkout configuration and stub disposable guest boundaries. Invoke main with cloud qualify and --config. Assert a saved report has six summaries, explicit blocked external paths, independent local results and no site calls.
- Expected pre-fix failure — the CLI rejects qualify because CLOUD lacks that choice. Capture the failure before adding dispatch.

## Tests to Add or Update

### 1. Local and scope tests

In `tests/test_qualification.py` and `tests/test_local.py`, exercise the first test plus published selection, local-only input rejection, disabled or mismatched public control, missing receiver authorization, changed cluster/profile/lease, shared fault refusal and cleanup after partial setup or interruption. Stub only infrastructure boundaries. Assert no unauthorized commands, continued independent checks, private report permissions and fixed diagnostics without sentinel secrets.

### 2. Controlled integration tests

In `tests/test_qualification.py`, drive run_cloud through a controlled operator with independently specified observations for every gate, single and multi-node placement, healthy sharing and separate dedicated allocations. Assert request contents, ordering, evaluator outcomes and saved evidence links. Exercise successful assertions with controlled data in temporary roots only. Simulated coverage must remain distinct in reports. Mutate one observation at a time.

| Test group | Positive fixture | Negative or incomplete fixture |
| --- | --- | --- |
| Private | All ticket destinations and protocol/family variants, matched controls, complete capture and denied guarded attempt | Dead receiver, timeout alone, wrong translation or attempt. Guarded auth rejection or delivered datagram even alongside missing data must persist incident and stop before next probe, then clean up |
| Public | Approved DNS and confirmed identifiable IPv4 TCP/UDP exchanges on qualifying ports | Wrong DNS, reserved port, mismatched payload, no receiver, changed policy or local simulation |
| Platform | Backend mTLS, routing, caller limits, independent readiness, smoke, remount and relocation, NFS, retention and paired ingress checks from plan | Wrong port, privileged readiness, backend still up, missing trace, unrelated job, loopback callback success, absent credential pair or shared-address mismatch |
| Enforcement | Explicit representative source and destination matrix, per-client credential and lifecycle links, newly vetted extension | Stale DNS, redirect without final observation, missing enabled client, exposed default credential, changed guard |
| Startup | Each runtime fault with stage and process evidence, quiet lifecycle and first protected attempts across every transition with controller on and off | Generic pod failure, Java observed, customer traffic, skipped controller state, second attempt only or unchanged identity after replacement |
| Operability | Every required workflow and eligible node, both architecture executions, restricted engine and installer family rejection | Missing node, bundle-only architecture, wrong rejection stage, weakened privilege, unexpected rollout or revision drift |

### 3. Installer reuse and reporting tests

In `tests/test_cloud.py` and `tests/test_qualification.py`, build private synthetic installer reports using actual workflow step shapes. Verify exact matches retain source links and make zero repeat calls. Change source, revision, digest, topology, node architecture, runtime, policy or workflow status individually. Verify only missing cases execute with prerequisites and unavailable ones stay visible. Reject failed cleanup, missing case details and unrelated report IDs. Confirm all six summaries persist after early failure, missing, simulated and inconclusive states remain distinct, and no incomplete report implies release success.

## Safe Verification Commands

- Focused — `python3 -m unittest tests.test_qualification -v`
- Related — `python3 -m unittest tests.test_cloud tests.test_local tests.test_runner tests.test_report -v`
- Full offline — `python3 -m unittest discover -v` with live flags unset.
- Disposable Docker — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v` and `LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live_cloud -v` on the authorized local daemon.
- Disposable KVM — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v`. Include qualification in the guest regression or additionally exercise the new CLI with a private local-only config for the same candidate. Assert available local checks pass, expected external gaps cause a nonzero incomplete run, and cleanup succeeds. Inspect actual report contents, since exit status alone cannot distinguish an expected gap from failure.

## Optional Developer Checks

None. Future designated live runs remain required for release. Document every unrun condition without assigning credit.

## Exit Criteria

- [x] Red test demonstrates the missing CLI path before implementation.
- [x] New, related and full safe tests pass, including available local checks.
- [x] Every gate and safety requirement has executable assertions and controlled integration coverage.
- [x] Default tests have no live side effects. Disposable runs preserve unrelated resources and clean up owned environments.
- [x] Failed controls, incidents, unsafe targets and mismatched reuse produce correct durable reports.
- [ ] Unrun live checks remain explicit release blockers. Independent automated review is clean.

## Implementation verification

The initial focused CLI regression failed with argparse SystemExit 2 for
qualify. The focused, related and complete offline suites passed after the
change. Discovery ran 65 tests with six opt-in skips. All five disposable
Docker checks passed in an isolated network namespace.

The first guest run classified the TCP timeout as unknown. After adding
explicit classification and continuous capture checks, the complete guest
coexistence regression passed for candidate 97b317593bfb96d9cce3ac693f3adca8
in report 18f737e70ec0c0ff4f92dc94a958d965. Both TCP ports timed out and both
UDP attempts were denied. The receiver logged both controls around each
attempt and no protected delivery. All 18 available steps passed, cleanup
succeeded and the suite returned the required incomplete result for auth,
public control, verify-nodes, initialize and smoke. No live designated site
was used. All six Cloud release gates still require installed evidence.
