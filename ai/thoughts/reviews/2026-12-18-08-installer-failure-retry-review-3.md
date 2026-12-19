# Installer failure and retry code review — Cycle 3

## Scope and Repository State

Reviewed the staged ticket 08 changes against main at 218717e, the Ticket 07 baseline. Seven earlier commits are already on main ahead of origin/main. No unstaged changes were present. Excluded untracked tickets 09–12 and other review records. Read the ticket, research, implementation and testing plans, both documentation changes, all changed suite paths and tests. Traced shared guest ownership, PTY behavior, installer bootstrap and rollout, backend diagnostics, scenario reset and report completion.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Independent reproduction and safe diagnostics | runner dispatch, selection_from, diagnostic, quota_denied and pending_backend require private checkout selection, exact exit and transcript, and independent evidence. The two pending lists agree with rollout.go resetting pending before its first read. | Dispatch, invalid selection, fault evidence and pending controller tests. Guest reports show both accepted deployment lists. | Implemented |
| Real interruption, durable recovery and unique bindings | retry_proxy holds successful API writes. terminal verifies prompt and signal. snapshot and preservation check the ordered record, protected bytes, state and unrecorded next UID. bindings_inventory accounts for three claims, PVs, classes and two Longhorn volumes above baseline. | Subprocess interruption, foreign checkpoint, preservation and both interrupted guests with authenticated invocation. | Implemented |
| Correct prerequisite and retry safely | inventory compares both namespaces and storage on refusal. Eligibility withdrawal requires renewed verification before promotion. Quota denial identifies the history claim. Database correction uses UID tests, TLS login and closed-stdin Reconcile. | Five corrected guests, evidence mutations and guard/input drift checks. Quota covers admission capacity as documented. | Implemented |
| Repeat and conflict | exercise verifies receipt, serving application and echo after repeating with preserved identities. Conflict compares the unowned Secret and inventory, then ends before deployment. | Receipt mutation test, repeat guest with two invocations, conflict guest with no downstream stages. | Implemented |
| Reporting, privacy and teardown | fault saves expected observations before restoration. run_local blocks later stages on error and destroys the owned VM in finally. No private payloads are returned from the proxy to reports. | Cleanup interruptions, mutation preconditions, secret canaries, failed credential attempt and journal checks below. | Implemented |

## Active Project Guardrails

None recorded. The review used Ubuntu-native tools and local evidence only. No connected target, sibling edits, live credentials or host storage changes.

## Open Questions and Assumptions

The retained credential attempt 6c20235 failed with unexpected-kubectl-error. The exact raw diagnostic is unavailable. The suite withheld fault credit, verified restoration and destroyed the guest. The later fa3ad03 run passed with both deployment names and independent backend evidence.

## Verification Results

Ubuntu commands from the project root with live opt-ins unset and pipefail enabled.

- PASS — `git diff --cached --check`
- PASS — `python3 -m unittest tests.test_local_retry -v 2>&1 | tail -5` — 11 passed, 9 skipped.
- PASS — `python3 -m unittest tests.test_local_install tests.test_local_retry tests.test_regressions -v 2>&1|tail -5` — 28 passed, 11 skipped.
- PASS — `python3 -m unittest discover -v 2>&1|tail -5` — 109 passed, 19 skipped.
- PASS — retained report audit below. The initial audit assumed the fixed stage list included all report rows. Inspection of Scenarios.application confirmed it appends a separate application row. Checked reset and invocation on that row.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_retry.GuestLive -v` — independently checked all nine retained case passes and additional database observations. No implementation edits in this cycle.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_install.GuestLive -v` — two retained baseline passes and expected missing receiver failure checked.

```sh
python3 - <<'PY'
import json,re
from suite.report import root
from suite.local_retry import CASES,ADVICE,DIAGNOSTICS,DATABASE,stages
seen=set()
for key in 'a93e2ef 42fae25 3725d56 ad35dad 2021ee2 2ac1884 c1955a5 5242047 a4511ba ce15c20 fa3ad03 6c20235 0e3e154 4f72806 6a9aaf1'.split():
 p,=(root()/'reports').glob(key+'*.json')
 raw=p.read_text()
 assert not re.search(r'PRIVATE KEY|Bearer |nonowner@|sessionId|CRYPTO_KEY_VALUE',raw)
 d=json.loads(raw)
 g,=d['environments']
 s={v['scenario']:v for v in g['steps']}
 assert s['release']['evidence']['candidate']=='97b317593bfb96d9cce3ac693f3adca8'
 assert g['cleanup']=='destroyed' and not g['releaseCredit'] and not (root()/(g['name']+'.json')).exists()
 c=g.get('case')
 print(key,c,d['status'])
 if key=='6a9aaf1':
  assert d['status']=='fail' and s['verify-nodes']['reason']=='node loomspan-lab control probe: public HTTPS check failed'
  continue
 if key=='6c20235':
  assert d['status']=='fail' and g['faultReason']=='unexpected-kubectl-error' and g['restoration']=='verified' and 'expectedFault' not in g
  continue
 assert d['status']=='pass' and not g['gaps'] and all(v['status']=='pass' for v in s.values())
 if not c:
  assert all(v['status']=='pass' for v in g['checks'].values())
  continue
 seen.add(c)
 assert tuple(s)[:2+len(stages(c))]==('release','cluster')+stages(c)
 if c=='repeat':
  assert g['repeat']=='verified' and g['repeatInitialization']['ready']
 else:
  f=g['expectedFault']
  assert f['suiteAdvice']==ADVICE[c] and g['restoration'] in ('verified','not-required')
  msg=DIAGNOSTICS[c] or 'none-interrupted'
  assert f['installer']==msg or c in DATABASE and f['installer']==msg.replace(': ',': loomspan-engine/deployment/execution-engine, ')
 if c!='conflict':
  assert g['steps'][-1]['reset']=='complete'
  assert [o['matched'] for o in g['steps'][-1]['operations'] if o['operation']=='invoke']==['A']*(1+(c=='repeat'))
assert seen==set(CASES)
PY
```

## Residual Risks and Optional Developer Checks

The audit verifies recorded outcomes and current journal absence. It cannot replay discarded private streams or establish fresh guest timing. Database deadline timing can expose an unexpected kubectl error and will correctly fail that run. No optional developer checks.

## Disposition

`clean`
