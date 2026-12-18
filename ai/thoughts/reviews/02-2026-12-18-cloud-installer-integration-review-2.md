# Cloud installer integration Code Review — Cycle 2

## Scope and Repository State

Full 5-Step Pipeline. Reviewed the tracked working tree and untracked implementation against main at 8223d41. The one commit ahead of origin/main provides the prerequisite fixture runner. No staged changes. Included README, CLOUD, ticket 02 and its research and plans, CLI and runner, Docker and environment changes, guest, candidate and release handling, Cloud orchestration, rehearsals, smoke and tests. Excluded ticket 03. Checked the sibling Cloud installer, network probes, workload manifests, policy rendering and REST contracts, including how hidden input, claim, preservation and teardown behave on errors.

## Findings

No open actionable findings.

## Findings Resolved in This Context

### [P1] Reject weakened engine protection on reuse
- Location: `suite/cloud.py:323-330`
- Scenario: An otherwise Ready installation loses restricted engine admission or its egress spec allows everything.
- Impact: Attach returned success despite drift. Cloud Check observes the RuntimeClass and network inventory but does not compare the deployed policy.
- Evidence: Both new attachment subtests returned zero before the fix.
- Fix: Require restricted admission and a live policy matching the selected installer's read-only render-egress output in health checks. Reject terminating objects and check before querying the serving publication.

### [P2] Reject conflicting recovery selections
- Location: `suite/cloud.py:448-450`
- Scenario: The replacement repeats a different version in the target configuration.
- Impact: Recovery silently used the primary build, reporting success for inconsistent inputs.
- Evidence: The new version conflict test returned zero before the fix.
- Fix: Reject differing release fields before either inventory or lease claim. Document inheritance and reuse the same pins in the paired fixture.

### [P2] Close the maintenance audit after unsuccessful transitions
- Location: `suite/rehearsal.py:138-142`
- Scenario: A rollback reports a different guard revision.
- Impact: The operator observation remained active into cleanup.
- Evidence: Four audit starts and three stops across the scripted transitions.
- Fix: Stop the audit in finally while retaining ownership checks. An unreachable or changed allocation still requires allocator intervention.

## Acceptance-Criteria and Plan Conformance

| AC | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1 | candidate, release, runner reports | source selection and canary checks | implemented |
| 2 | inventory, admin and installer steps | omitted dependency and ordering tests | implemented |
| 3 | attach, health and HTTPS origin | composed attach and protection drift | implemented |
| 4 | prepare, check, fresh, publish | scripted workload and HTTP responses, local dependency observations | implemented |
| 5 | reuse and reconcile | composed identity and invocation | implemented |
| 6 | fault and audit | three fault workflows, adverse prompt, node and mutation | implemented |
| 7 | pin, claim, interruptions, worker | retry and replacement tests | implemented |
| 8 | common profile and promote | local/public inputs and public opt-in tests | implemented |
| 9 | maintenance, inventory, release | upgrade, rollback, audit closure, architecture pins | implemented |
| 10 | backup and recovered | paired replacement, missing sidecar, changed trace, credential and source conflicts | implemented |
| 11 | Report, cleanup, CLOUD.md | redaction, interruption, failure and save-before-release | implemented |
| 12 | explicit candidate or published selection | scripted builds and retained candidate load | implemented |
| 13 | run_local and guest bootstrap | GuestLive and inspected private report | implemented |
| 14 | capacity, VirtualMachine, scoped destroy | insufficient capacity, network and cleanup tests, coexistence harness | implemented |
| 15 | isolated guest and authorized site controls | offline rejection and public hostname tests | implemented |

## Active Project Guardrails

None recorded. Retained Full 5-Step Pipeline throughout, including fixes. No live external calls or existing clusters used.

## Open Questions and Assumptions

Designated sites must provide the documented trusted operator and immutable target inputs. Receipt of a valid operator response cannot independently demonstrate real site behavior.

## Verification Results

- FAIL before fixes, PASS after — `python3 -m unittest tests.test_cloud.CloudTests.test_attach_rejects_weakened_protection tests.test_cloud.CloudTests.test_replacement_cannot_override_release tests.test_cloud.CloudTests.test_maintenance -q` reproduced all four failing assertions.
- FAIL during fixes — `python3 -m unittest tests.test_cloud tests.test_local -q` found the paired fixture used different archive paths. Corrected the fixture to repeat the base selection.
- PASS — `python3 -m unittest tests.test_cloud tests.test_local -q` ran 27 with one opt-in skip.
- PASS — `python3 -m unittest discover -q` ran 51 with six opt-in skips.
- PASS — `git diff --check`.
- PASS — retained candidate selection and offline policy rendering returned a NetworkPolicy with egress, podSelector and policyTypes.

```sh
unshare -Urn python3 - <<PY
from suite.candidate import select
from pathlib import Path
from tempfile import TemporaryDirectory
import json, subprocess
with TemporaryDirectory() as d:
    release = select(dict(source="checkout", candidate="97b317593bfb96d9cce3ac693f3adca8"), Path(d))
    profile = Path(d)/"network"
    profile.write_text(json.dumps(dict(Version=1, Nodes={"test":"uid"}, Routes=["10.0.0.0/24"], Translations=[], Pods="10.42.0.0/16", Services="10.43.0.0/16", DNS="10.43.0.10", Private="10.0.0.1:80", NFS="10.0.0.2:2049", ProbeImage=release.images["backend"], PublicHost="unused.invalid")))
    manifest = json.loads(subprocess.check_output([release.installer, "render-egress", "--context", "test"], env=dict(LOOMSPAN_NETWORK_PROFILE=str(profile))))
    assert manifest["spec"]["egress"] and manifest["metadata"]["name"] == "loomspan-engine-workload-egress"
    print(manifest["kind"], sorted(manifest["spec"]))
PY
```

## Residual Risks and Optional Developer Checks

- NOT RUN again — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` and the disposable fixture live suites. This cycle changed only designated-site checks, tests and instructions. Inspected private build and guest reports. The build passed and guest report e4da667f0df5874311c35fe75ccb04bd had 16 passing steps, unmet Auth and public control, three skipped dependents, nonzero outcome and destroyed allocation.
- NOT RUN — designated commands in CLOUD.md. No authorized live site or published release. Release blockers include both real ingress modes, hosted Auth and migrated database, successful control and deployment preflight, publish, invoke, reuse, attachment, fault handling, worker, maintenance and rollback, native architecture matrix and paired recovery including Gate 6. Controlled responses cover suite behavior only.

## Disposition

fixes-applied. A fresh independent review is required.
