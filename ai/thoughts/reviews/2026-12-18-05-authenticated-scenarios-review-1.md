# Authenticated scenarios code review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline. Reviewed work against local main 99e2abb, the recorded clean start four commits ahead of origin/main. No staged files. Scope includes the guest Python and Go changes, local engine option, authenticated tests, both guides and ticket, plus untracked scenario code, scenario tests, Responses fixture, research and both plans. Checked Cloud's status and invocation contracts in the read-only sibling and traced actual Target, report and guest lifetimes.

## Findings

### [P1] Reject gateway responses as proof of denial or absence
- Location: `suite/scenarios.py:257`
- Scenario: Connected ingress returns its own 404 during the nonowner status read or the first owner read after DELETE. The control still works.
- Impact: A failed permission check or incomplete deletion could be reported as successful and allow reuse.
- Evidence: Both gateway regressions passed through the original adapter without raising. Cloud's application_status_rest.go:19 and applications_rest.go:121 return a specific JSON message.
- Fix: Check the application error envelope before accepting connected 404s.

### [P2] Distinguish unavailable observation commands during setup
- Location: `suite/scenarios.py:216`
- Scenario: The initial Target.health subprocess times out or exits unsuccessfully.
- Impact: Missing setup evidence was classified as a failed run step instead of an unmet prerequisite.
- Evidence: suite/cloud.py process converts these to suite Error. Both controlled cases reported fail before the fix.
- Fix: Map those two codes to Missing only for initial verification. Identity mismatches and application failures still fail.

## Findings Resolved in This Context

Both fixed. Rechecked connected entry, write pins, TLS, credential rotation, denied reads, deletion, failure recording and exit alongside unchanged guest operations. No outstanding actionable findings.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Separate local publications | Per-call slug, revision selection, receipt and current checks around invocation | GuestLive exact model-dependent expectations, two distinct recorded publications, test_two_private_applications | implemented |
| Permissions and expiry | Same-resource role reads, guest mint per request, pinned files, 401 block | test_authenticated_proof, test_reset_ownership, test_connected_selection | implemented |
| Connected selection and stale results | Explicit allocation and health checks, no redirects, one invocation | test_connected_selection, test_replacement_failures, test_polling_and_drift | implemented |
| Owned cleanup and privacy | New ID checks, bounded reset with owner control, blocked reuse, hashed identifiers | test_reset_ownership, test_private_evidence, negative guest report and report exit checks | implemented |
| Isolated model and grace configuration | Guest-only local route, opt-in persistent engine setting | test_engine_manifest and retained guest configuration | implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

The caller maintains exclusive site access and supplies an owner control. Invocation has no version field, so verification relies on fresh creation, stable serving state and pack-specific output.

## Verification Results

- FAIL before fixes — `python3 -m unittest tests.test_scenarios.Tests.test_connected_selection -v` — four added regressions.
- PASS after fixes — `python3 -m unittest tests.test_scenarios -v` — 7 tests, 1 skip.
- PASS — `python3 -m unittest tests.test_scenarios tests.test_authenticated tests.test_cloud tests.test_report -v` — 43 tests, 2 skips.
- PASS — `python3 -m unittest discover -v` — 89 tests, 8 opt-in skips.
- PASS — `git diff --check` and `gofmt -l suite/guestapi/main.go tests/fixtures/responses.go` — no output.
- NOT RUN this cycle — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_scenarios.GuestLive -v`. Fixes affect only connected execution. Independently checked the retained reports with the following passing command.

```sh
python3 - <<PY
import json
from pathlib import Path
from suite.virtual import VirtualMachine
def load(run):
    return json.loads((Path.home()/".loomspan-suite/reports"/(run+".json")).read_text())
r=load("30efda119529cefee759941a1cafbc24")
g,=r["environments"]
assert r["status"]=="pass" and g["cleanup"]=="destroyed" and not VirtualMachine(g["name"]).path.exists()
assert g["steps"][0]["evidence"]["candidate"]=="97b317593bfb96d9cce3ac693f3adca8"
a,b=g["steps"][-2:]
assert all(a[k]!=b[k] for k in ("application","request","version","revision"))
for s in [a,b]:
    assert s["reset"]=="complete" and s["status"]=="pass"
    assert [e["http"] for e in s["operations"][:11]]==[200,201,200,404]+[200]*7
n=load("4c25b6cb42cd4cc9b03b621885bc70e4")["environments"][0]["steps"][0]
assert n["reason"]=="stage" and n["reset"]=="complete"
PY
```

## Residual Risks and Optional Developer Checks

Connected coverage uses doubles. No external installation, Supabase or email was exercised. The Cloud 404 check fails closed if the error wording changes. No optional checks.

## Disposition

`fixes-applied`
