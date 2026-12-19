# Cloud upgrade and rollback Code Review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline. Reviewed main against f3ec59a, the pre-ticket maintenance implementation. The ten commits ahead of origin/main already existed before this change. No staged changes. Reviewed the tracked CLI, lifecycle, image and bootstrap edits, installer test, ticket and docs, plus untracked upgrade fixture, tests, research and both plans. No unrelated modifications identified. Inspected the read-only Cloud commit comparison, build receipt generation, candidate validation and shared health, persistence, failure and teardown paths.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Distinct reviewed builds and one serving application | local_upgrade.load_pair binds clean revisions, bundle and guard hashes, Framework, receipt and at least one distinct amd64 payload and OCI chain. local_images.guest_release shares executor and trust inputs. Persistence.verify checks exact nonce response and original receipt. | test_pair_identity, test_transition_identity and retained build comparison below | implemented |
| Access, variables, history, encryption and protection | Persistence checks exact membership, Manager access, configured variable, prior rows and one fresh row. InstalledFixture.inspect and Target.health validate encrypted bindings, policy, workload and guard. UpgradeFixture adds installed guard SHA and fixed bootstrap. | test_snapshot_drift, credential tests, maintenance suite and retained 1 → 2 → 3 results | implemented |
| Compatible return to A | Both directions use matching Reconcile binary and explicit image pair. compare_transition checks changed processes and stable installation context. Cloud source diff under platform and execution-engine contains only documentation and comments. Exact architecture-specific helper pins accommodate build metadata while retaining A on the node. | test_transition_identity, mixed and stale cases, two control requests each way and exact effective A references on return | implemented |
| Private evidence, blocked successors and teardown | run_local records both builds before provisioning. MaintenanceFixture retains private comparisons in memory. disposable checks ownership, and cleanup requires a created VM. | test_invalid_selection, test_upgrade_failure_blocks_return, retained reset and VM absence | implemented |

## Active Project Guardrails

None recorded. The guest-only route preserves installer preflight, TLS and guard checks.

## Open Questions and Assumptions

The suite trusts its own private passing build reports. The ordered pair grants no compatibility claim for any other revision.

## Verification Results

- PASS — `python3 -m unittest tests.test_local_upgrade -v` — 7 tests, 1 opt-in skip.
- PASS — `python3 -m unittest tests.test_local_upgrade tests.test_local_install tests.test_local_maintenance tests.test_local_retry -v 2>&1 | tail -6` — 45 tests, 12 skips.
- PASS — `python3 -m unittest discover -v 2>&1 | tail -6` — 143 tests, 21 skips. Both summaries reported OK.
- PASS — `git diff HEAD --check` and per-file `git diff --no-index --check /dev/null PATH` for all untracked files, checking for ordinary difference status 1.
- PASS — The command below revalidated the exact saved release objects against both retained builds and checked the private guest report. Output was baseline A 1, upgrade B 2, rollback A 3.

```sh
python3 - <<"PY"
import json, re, tempfile
from pathlib import Path
from suite.local_upgrade import load_pair, compare_transition
from suite.virtual import VirtualMachine
from suite.environment import root
run = "9811905066a388fb9a379b4050ecde3f"
cfg = dict(source="checkout", candidate="97b317593bfb96d9cce3ac693f3adca8", upgrade="c479a4ac82bac5d5fd3a87f59e44b6d3")
path = root()/"reports"/(run+".json")
raw = path.read_text()
assert not re.search("PRIVATE KEY|Bearer |owner@|sessionId|CRYPTO_KEY_VALUE",raw)
data = json.loads(raw)
group, = data["environments"]
assert data["run"] == run and data["status"] == "pass"
assert not group["releaseCredit"] and group["cleanup"] == "destroyed"
assert group["name"] == "cloud-"+run and not VirtualMachine(group["name"]).path.exists()
assert all(s["status"]=="pass" for s in group["steps"]) and group["steps"][-1]["reset"]=="complete"
ev = {s["scenario"]:s.get("evidence") for s in group["steps"]}
with tempfile.TemporaryDirectory() as tmp:
    pair = load_pair(cfg,Path(tmp))
    assert ev["release"] == {k:v.evidence for k,v in pair.items()}
assert ev["database"]["encrypted"]
checks = group["checks"]
assert checks["network"]["status"] == "pass"
start = checks["baseline"]
for n,(action,key) in enumerate(zip(("baseline","upgrade","rollback"),"ABA"),1):
    item = checks[action]
    assert item["status"] == "pass" and item["history"] == n
    assert all(item[f] for f in ("firstInvocation","guarded","manager","variable","credentials","storage","settings"))
    assert all(item[f]==start[f] for f in ("application","revision","request","version","limits"))
    current = item["after"]
    target = ev["workloads"][key]
    assert target["base"] == ev["release"][key]["images"]
    assert current["images"] == target["images"] and current["build"] == key
    assert all(current[f]==start["after"][f] for f in ("installation","policies","guard","boot"))
    for role,image in current["images"].items():
        platform = target["oci"][role]["platforms"]["amd64"]
        assert current[role]["imageID"] in (image.split("@")[1],platform["manifestDigest"],platform["configDigest"])
    if n>1:
        assert item["heads"] == 2 and item["before"] == previous
        compare_transition(previous,current)
    previous = current
    print(action,key,n)
PY
```

- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE="$A" LOOMSPAN_UPGRADE="$B" python3 -m unittest tests.test_local_upgrade.GuestLive -v` was not repeated in review. The implementation run supplied the complete retained evidence checked above. No implementation changes occurred in review.

## Residual Risks and Optional Developer Checks

The retained run proves this pair in one isolated guest. Hosted authentication, public connectivity, email and unreviewed downgrade paths remain outside coverage. No optional checks.

## Disposition

- `clean`
