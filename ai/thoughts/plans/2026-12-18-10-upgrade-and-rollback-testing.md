# Cloud upgrade and rollback testing plan

## Change Summary

Exercise the local-upgrade path in `2026-12-18-10-upgrade-and-rollback.md` for Ticket 10. Require independent evidence of the two original builds, their guest overrides, a serving baseline, both compatible image transitions and safe cleanup.

## Impacted Areas and Risks
| Category | Risk | Planned evidence |
| --- | --- | --- |
| Selection | Same version hides identical or mixed content | Pair validation and verified OCI fixtures |
| Installer | Wrong binary, stale pods, accidental bootstrap rewrite | Command capture and real running digests |
| Persistence | Lost history, republished app, exposed variable | Same receipt, fresh nonce, exact rows and secret comparisons |
| Protection | Relaxed guard, policy or encryption | Negative drift tests and live inspection |
| Isolation | Failure advances workflow or damages another cluster | Blocked stages, ownership checks and sentinel |

## Existing Coverage and Environment Constraints

`tests/test_local_maintenance.py` covers Persistence, role replacement, snapshots and opt-in KVM. `tests/test_local_install.py` covers real installer fixture boundaries and `tests/test_local_retry.py` failure handling. Keep those checks intact. No active design-lens constraints. Offline tests use unittest, temporary private files and patched boundaries without live Docker, network, credentials or KVM.

For live evidence use Ubuntu-native Python, local Docker, cached verified dependencies, JDK and disposable /dev/kvm guest as in CLOUD.md. Set A to retained run `97b317593bfb96d9cce3ac693f3adca8` after verification. Build B from a clean temporary clone at the reviewed commit with `python3 -m suite cloud build --config "$BUILD_CONFIG"` using the documented private build config and read-only Framework source. Set B to its successful run ID. Use neither sibling working-tree changes nor external test targets. Reuse retained artifacts only through normal validation.

## Failing Test First
- Name — test_local_upgrade_dispatch
- Type — offline CLI integration in `tests/test_local_upgrade.py`.
- Arrange/Act/Assert — supply a private checkout config with two valid different run IDs to main, patch run_local and require exactly one installed authenticated disposable upgrade invocation with both IDs.
- Expected pre-fix failure — the CLOUD choices reject local-upgrade before dispatch.

## Tests to Add or Update

### 1. test_pair_identity
- Unit tests in `tests/test_local_upgrade.py`. Use temporary separate roots, synthetic release records and small digest-correct OCI blobs. Stub installer execution. Accept reviewed same-label builds with distinct backend layers and shared engine.
- Reject unsafe files, changed config, extra target fields, malformed or duplicate IDs, dirty, reversed or unknown commits, differing Framework or guard, missing platform, changed archive or receipt, wrong role or bundle, same amd64 layers with only new metadata or ARM changes. Assert no provisioning or Reconcile.

### 2. test_transition_identity
- Offline fixture tests in `tests/test_local_upgrade.py`. Record imports and command arguments with fake lab and subprocess boundaries. Check A initialization, B and retained A installer and image pairs, profile bytes, shared executor and trust roots, two HEADs and diagnostic success. Verify A bootstrap stays fixed while active backend changes.
- Mutate one input at a time including mixed effective refs before dispatch, stale CRI ID, old pod or container on changed role, changed Deployment, guard marker, policy UID, Secret, DB binding, profile, issuer, boot and settings. Require a failure at the affected boundary. Exercise shared and changed engine process expectations.

### 3. test_upgrade_failure_blocks_return
- Offline runner tests in `tests/test_local_upgrade.py`. Use temporary report storage and fake VM lifecycle as in maintenance tests. Inject ownership mismatch, failed baseline, partial upgrade timeout, failed persistence check, failed rollback, interrupt and failed destroy. No later mutation after a failed gate, no false rollback credit and no destruction without creation. Check serialized statuses, failed exit and absence of seeded secret or diagnostic strings.

### 4. GuestLive.test_upgrade
- Opt-in integration in `tests/test_local_upgrade.py`. Use locked(), temporary private config, sentinel KUBECONFIG and actual run_cloud with no installer or guard doubles.
- Require successful setup, protected network and baseline → upgrade → rollback, distinct verified base and guest identities for changed roles, observed A/B/A image IDs, unchanged installation and policy identities. Require one application, confirmed revision, version, request, Manager and variable access, quotas, fresh validated responses and exact prior history plus one row each time. Assert encrypted bindings, unchanged credentials and guard checks pass.
- Read the saved report. Check both build links, simulated dependency gaps, releaseCredit false, no credentials, bearer tokens, private keys, raw owner emails or session values. Assert reset completed, cleanup destroyed, VM path gone, sentinel unchanged and exit zero.

## Safe Verification Commands
- Focused `python3 -m unittest tests.test_local_upgrade -v`
- Related `python3 -m unittest tests.test_local_upgrade tests.test_local_install tests.test_local_maintenance tests.test_local_retry -v`
- Full offline suite `python3 -m unittest discover -v` with all live opt-ins unset.
- Configured gate `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE="$A" LOOMSPAN_UPGRADE="$B" python3 -m unittest tests.test_local_upgrade.GuestLive -v`. Record run IDs and actual outcome. Missing or identical artifacts block live evidence. Never substitute a simulated pass.

## Optional Developer Checks
- None.

## Execution notes

- The red run of `python3 -m unittest tests.test_local_upgrade -v` failed at argparse with invalid choice `local-upgrade` before dispatch was added.
- WSL has no adjacent Framework checkout. The read-only Git source at `/mnt/c/opendev/code/loomspan-framework` contains the required locked Framework commit. Used a private detached Cloud clone. Build `e2df7cdf6c3d5563f33e24921a0b0bf9` stopped at `go-tests`. Retried the unchanged build with local diagnostic capture for failed test names.
- Diagnostic retry `6caf68ae26c48d390d71a731562ec563` identified the profile and workspace rejection tests. The temporary setup's umask 077 also masked the intentional 0755 test directories. Kept the outer temporary directory 0700 and configuration 0600. Ubuntu's default umask allowed both negative tests to run as designed. `python3 -m suite cloud build --config /tmp/tmp.W7Cy4FjsWQ/build.json` passed as B `c479a4ac82bac5d5fd3a87f59e44b6d3`. Both amd64 payloads, layers, configs and manifests differ from A `97b317593bfb96d9cce3ac693f3adca8`.

- Final focused, related and offline discovery runs passed (7 with 1 skip, 45 with 12 skips, 143 with 21 skips). The configured GuestLive command passed without skips in 1441.436 seconds. Private report `~/.loomspan-suite/reports/9811905066a388fb9a379b4050ecde3f.json` records the same confirmed publication on A, B and restored A with history counts 1, 2 and 3, two control requests per Reconcile, stable guard, policy and encrypted installation checks, complete reset and destroyed guest. The sentinel kubeconfig stayed unchanged.

## Exit Criteria
- [x] CLI red test fails for missing dispatch before implementation and passes afterward.
- [x] Focused, related and complete offline tests pass without live side effects.
- [x] Negative cases prove mixed builds and protection drift cannot earn credit.
- [x] Real guest proves the four acceptance criteria including return to A and cleanup. Report any unexecuted gate and remaining risk.
- [x] No optional observation substitutes for automated evidence.
