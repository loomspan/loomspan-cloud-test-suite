# Reusable local Cloud environments Code Review — Cycle 2

## Scope and Repository State

Full 5-Step Pipeline. Ticket 12 begins at main 36e1fa5. The 12 commits ahead of origin/main predate this work. No staged changes. Reviewed tracked CLI, environment, VM, local installer helper, scenario and guide changes plus untracked reusable module, tests, research and both plans. Excluded prior review records. Traced the existing candidate validation, disposable runner, installation actions, authentication, application cleanup and report writer.

## Findings

### [P2] Distinguish interrupted execution from skipped stages
- Location: `suite/reusable.py:188`, `suite/reusable.py:269`
- Scenario: Interrupt preparation at Check or installation at proof, after earlier stages have modified the guest.
- Impact: The summary reported skipped infrastructure or installation even though the step list recorded successful mutations. This obscured how far a failed run got.
- Evidence: The new interruption test first failed with skipped instead of started on preparation. The same summary initialization applied to installation.
- Fix: Record started before saving the first running stage. Preserve executed on verified success and skipped when the group never begins.

## Findings Resolved in This Context

Fixed the reporting discrepancy and tested both interruptions through dispatch and persisted reports. Rechecked the changed paths, including early rejection and success. No outstanding findings.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Explicit provisioning, preparation, installation, independent reuse | Guest dispatch, ordered fixture stages, baseline and restore, live VM and installation comparison | Lifecycle transitions and seven retained subprocess reports with matching guest, build, derived images and installation | Implemented |
| Scoped reset, drift, locking and stale results | Nonblocking suite lock, private pending ownership, exact absence response, control checks, quarantine and fresh report per invocation | Lifecycle lease, drift, dependencies, reset, failed case and scenario tests, two distinct live application IDs | Implemented |
| Disruptive isolation, interruption and destruction | CLI and dispatch allowlist, generic command rejection, private journal projection, resource IDs and labels, untagged image and scratch cleanup | Selection, interrupted private files, replacement and retry tests, verified local resource absence | Implemented |
| Documentation, reporting and privacy | README, CLOUD, filtered evidence, masked errors and explicit stage dispositions | Private canaries, interruption test and live report checks | Implemented |

## Active Project Guardrails

None recorded. The disposable qualification path, guard, installer preflight and TLS checks remain intact.

## Open Questions and Assumptions

None.

## Verification Results

- PASS — `python3 -m unittest tests.test_reusable.Lifecycle.test_create_clean -v`
- FAIL then PASS — `python3 -m unittest tests.test_reusable.Lifecycle.test_interrupted_stage_reporting -v` reproduced the finding and passed after the fix.
- PASS — `python3 -m unittest tests.test_reusable tests.test_environment tests.test_local_install tests.test_scenarios tests.test_regressions -v` (45 total, four opt-in skips after fix).
- PASS — `python3 -m unittest discover -v` (168 total, 23 opt-in skips after fix).
- PASS — `git diff --check HEAD` and the untracked whitespace check below.
- PASS — Independently checked the latest retained live sequence from 8f58bde3d7cef736360d78e78731add6 through de9f4d42316cf5d1b23e7990740d396a, including Docker and filesystem teardown.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_reusable.GuestLive -v` in this context. The latest live run began after the lifecycle implementation and tests were in place. This review only changed the intermediate reporting state, covered by the new failure injections.

<details>
<summary>Executed verification commands for untracked files and retained evidence</summary>

```sh
python3 - <<'PY'
from subprocess import check_output, run
for p in check_output("git ls-files --others --exclude-standard -- suite tests ai/thoughts/plans ai/thoughts/research".split()).decode().splitlines():
    result = run(["git","diff","--check","--no-index","/dev/null",p],capture_output=True)
    assert result.returncode in (0,1) and not result.stdout and not result.stderr,p
    print(p)
PY
python3 - <<'PY'
import json
from suite.reusable import PREPARE, INSTALL
from suite.environment import root
from suite.docker import docker
name = "reuse-a0d4962a23f71d892105036f"
paths = sorted((root()/"reports").glob("*.json"), key=lambda p:p.stat().st_mtime)[-7:]
groups = []
for p in paths:
    raw = p.read_text()
    assert not p.stat().st_mode & 0o077
    assert not any(key in raw for key in ("Bearer ", "PRIVATE KEY", "password", "sessionId", "CRYPTO_KEY_VALUE", "private-canary", "nonowner@"))
    report = json.loads(raw)
    group, = report["environments"]
    assert p.stem == report["run"] and report["status"] == "pass"
    assert group["name"] == name and group["releaseCredit"] is False
    assert all(s["status"] == "pass" for s in group["steps"])
    groups.append(group)
    print(p.stem,group["action"])
assert [g["action"] for g in groups] == "create prepare install run run reset destroy".split()
a,b,c,d,e,f,h = groups
assert a["provision"] == "executed" and b["infrastructure"] == c["installationStages"] == "executed"
for g in groups[1:-1]:
    assert g["identity"] == a["identity"] and g["build"] == a["build"]
    assert g["images"] == b["images"] and g["provision"] == "reused"
    if g != b:
        assert g["installation"] == c["installation"] and g["infrastructure"] == "reused"
assert tuple(s["scenario"] for s in b["steps"]) == PREPARE
assert tuple(s["scenario"] for s in c["steps"]) == INSTALL
for g,k in [(d,"membership"),(e,"publication")]:
    step, = g["steps"]
    assert g["checks"][k]["status"] == "pass" and step["reset"] == "complete"
    assert g["installationStages"] == "reused"
assert d["steps"][0]["application"] != e["steps"][0]["application"]
assert f["reset"] == "nothing-to-reset" and h["cleanup"] == "destroyed"
assert not (root()/(name+".json")).exists() and not list(root().glob(".guest-"+name+"-*"))
for kind,key in [("container","server"),("image","image")]:
    assert a["identity"][key] not in docker(kind,"ls","-a","--no-trunc","-q").decode()
PY
```

</details>

## Residual Risks and Optional Developer Checks

Interruptions and conflicting ownership were tested with controlled doubles. The live evidence covers the successful lifecycle. No additional developer check requested.

## Disposition

`fixes-applied` — fresh independent review required.
