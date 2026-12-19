# Local installer testing plan

## Change Summary

Verify that the packaged checkout installer creates the only Cloud deployment used for authenticated regressions in a new disposable guest. Follow `2026-12-18-07-local-installer.md` and ticket 07.

## Impacted Areas and Risks

| Category | Risk | Planned evidence |
| --- | --- | --- |
| Target and lifecycle | Wrong cluster, leaked resources | selection rejection, sentinel and destruction |
| Trust and provenance | Forged probe or mistaken stock identity | real negative control and digest mutations |
| Installation | Partial bootstrap accepted | stage ordering and live identity comparisons |
| Recovery | Replacement supplied by test fixture | controller lineage and first invocation |

## Existing Coverage and Environment Constraints

Python unittest modules test_local, test_authenticated and test_regressions cover the negative rehearsal, guest session and hand-built deployment. Reuse their temporary mode-0600 selection, patched boundaries, locked GuestLive and sanitized report assertions. No project design guardrails are active. Keep LOOMSPAN_LIVE unset. KVM requires Ubuntu Docker, /dev/kvm, capacity per CLOUD.md, verified dependencies, local Go and Java 21 tools, sibling build inputs and the retained amd64 checkout. Use only ephemeral virtual disks, no external test endpoints.

## Failing Test First

- Name `test_local_install_dispatch`
- Type offline CLI test in `tests/test_local_install.py`
- Arrange a private checkout selection, intercept provisioning and call main with cloud local-install and --config. Assert one installer workflow with all four cases and no site dispatch.
- Before implementation argparse rejects the missing CLOUD choice.

## Tests to Add or Update

All tests below belong in `tests/test_local_install.py`.

### 1. `test_stage_dependencies`

Offline orchestration with stubbed VM and instrumented stage actions. Reject foreign targets, malformed selection and missing archives before creation. Require guard preparation, complete Check and matching verify-nodes output before promotion, readback and Initialize. Inject missing DNS, failed command, unverified observation, wrong revision, changed node, incomplete deployment and interruption. Assert downstream calls absent, named failed and blocked steps, nonzero result, ownership-safe cleanup even on errors. Check cleanup failure separately. Preserve existing CLI cases and selection errors.

### 2. `test_fixture_identity`

Offline tiny OCI archive with known layer and config bytes. Verify stock identities unchanged, recompute derived layers and platform digests, inspect additions for only expected trust and executor inputs, verify effective profile and overrides. Reject corrupted base, wrong CRI ID or missing fixture. Check no private key, passphrase, bearer, raw logs or injected secret appears in reports on either path.

### 3. `test_installed_health`

Offline sanitized Kubernetes and bootstrap responses with valid reference relationships, mutate one field per subtest. Reject wrong image, stale readiness, unguarded template or Pod, extra permissive policy, wrong issuer or origin, mismatched or mutable bootstrap credentials, missing migration, unencrypted or swapped Longhorn handles, mismatched binding UIDs and whole-share mount. Verify positive evidence excludes credential values. Exercise wrong ingress trust or hostname in the isolated guest.

### 4. `test_controller_recovery`

Offline model of Deployment, ReplicaSet and Pod. Reject foreign owner, changed UID, stale instance and lost backend or binding identity. Confirm UID-constrained deletion and controller replacement without fixture provisioning. Reuse test_regressions publication and recovery assertions for invalid publication and first post-restore invocation. Ensure failed cases cannot be reported as passing.

### 5. `GuestLive`

Opt-in KVM integration following tests.test_regressions.GuestLive. Run the documented command path twice with the same checkout under the suite lock and sentinel KUBECONFIG. Assert successful Check, actual verified promotion, full Initialize, installed identities, trusted ingress, invalid and valid authentication, migrations, console connection, encrypted bindings, isolation, grant/revoke, A/B/invalid and restored first B response. Compare fresh cluster, installation, issuer, storage and application identities. Require separate stock and effective provenance, connected gaps, no release credit, redaction, destroyed VM and unchanged sentinel. In another VM remove a required control before verification, retain real probe execution and assert blocked promotion and initialization, failure attribution and cleanup. No simulated installer success is acceptable as live evidence.

## Safe Verification Commands

- Focused `python3 -m unittest tests.test_local_install -v`
- Related `python3 -m unittest tests.test_local tests.test_authenticated tests.test_regressions tests.test_scenarios -v`
- Full offline `python3 -m unittest discover -v` with live gates unset
- Configured local gate `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_install.GuestLive -v`

## Optional Developer Checks

None.

## Exit Criteria

- [x] Dispatch failed for the missing choice before implementation and passes afterward. The first `python3 -m unittest tests.test_local_install -v` rejected local-install with argparse exit 2.
- [x] Focused, related and full offline tests pass without live operations.
- [x] Gate records two independent successful installations and missing-control failure with cleanup.
- [x] All four ticket criteria have executable evidence including credential, isolation and recovery checks.
- [x] Report actual commands, run identities and remaining gaps. Skips never count as successful live verification.

## Executed evidence

The offline suite ran 108 tests with 98 passes and 10 gated skips.
The opt-in GuestLive test then passed in 2733 seconds with the retained
checkout above. Reports are private under ~/.loomspan-suite/reports.

- 239e11d2825c7eba315d455615484859 passed with installation 4212b807-e1ab-4e10-9491-54bab626d20b.
- 4d0fbdafbe9b123f23793b403dab2b60 passed with installation d76d3529-684c-48fa-893b-2f5c9963247b.
- cdb7c2c02275bf6f051b8278c7d2905e failed as intended at verify-nodes with the ordinary public HTTPS probe. Promotion and Initialize were blocked.

Both installations verified the nine prerequisites, two HTTPS HEADs in each
preflight, real deployment readiness, ingress trust and rejection, bootstrap
credentials, encrypted bindings, migration version 16, mTLS, authentication,
socket isolation, membership, publication and first B invocation after a
controller replacement. Fresh clusters, installations, storage bindings,
issuer signing keys and six regression applications were distinct. All
three guests were destroyed and the sentinel remained unchanged. Hosted,
public connectivity, email, cross-node and release claims remain excluded.
