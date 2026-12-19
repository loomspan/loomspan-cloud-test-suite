# 09 Reconcile and restart Code Review — Cycle 1

## Scope and Repository State

Reviewed main at 47af3ea. The nine commits ahead of origin/main cover preceding work and future tickets. No changes were staged. Compared HEAD with CLOUD.md and the changes in authenticated.py, boot.sh, local.py, local_install.py, runner.py and virtual.py. Read the untracked maintenance module, tests, ticket, research and both plans. Traced the CLI, installer, guest transport, ownership checks, readiness, scenario lifecycle, reporting and cleanup.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion and decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Reconcile twice on installed checkout | reconcile checks the complete transcript and two additional control requests. snapshot pins storage, secrets and processes. | test_reconcile_settings, test_snapshot and both retained runs | Implemented |
| Persist one setting | settings_file uses the config subdirectory and atomic rename. change checks the effective upload limit and unchanged companion limits. | test_reconcile_settings and combined run maintained 12345678 through reboot | Implemented |
| Protected recovery | replace_role verifies both controller links and uses UID deletion. reboot requires a changed guest boot ID. inspect checks guard marker and privileges. compare distinguishes process and Pod replacement. | test_replacement, test_reboot, test_snapshot and combined run | Implemented |
| Preserve application and history | Persistence verifies Manager access, variable-dependent output, immutable confirmed receipt, current revision and complete prior history. Only serving and visibility probes retry. | test_preservation and cumulative histories of eight and three challenges | Implemented |
| Selection, confidentiality and cleanup | Private checkout config is rechecked before provisioning. Only the created VM can be rebooted through its isolated SSH transport. Reports omit private values. Scenario reset and VM destruction run on failure. | test_selection, test_blocking, test_preservation and both journals absent | Implemented |

## Active Project Guardrails

None recorded. The review used Ubuntu-native checks and made no changes to either sibling checkout.

## Open Questions and Assumptions

None.

## Verification Results

- PASS — `python3 -m unittest tests.test_local_maintenance.Maintenance.test_selection -v`
- PASS — `python3 -m unittest tests.test_local_maintenance tests.test_local_install tests.test_local_retry tests.test_regressions -v 2>&1 | tail -6` (47 tests, 12 skipped)
- PASS — `python3 -m unittest discover -v 2>&1 | tail -6` (136 tests, 20 skipped)
- PASS — `git diff --check HEAD && ! git ls-files --others --exclude-standard -z | xargs -0 rg -n '[[:blank:]]+$'`
- NOT RUN in review — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_maintenance.GuestLive -v`. Both Step 4 reports identify this candidate and Cloud ad6619c. No implementation changes required repeating the live run.
- PASS — Independently checked retained reports with the following command. Each had one grant, write and publication, no skipped dependencies, completed reset, destroyed VM and absent journal.

```sh
python3 - <<'PY'
import json
from suite.environment import root
from suite.virtual import VirtualMachine
from suite.local_maintenance import sequence,compare
for run,case in [('577cc65a94fe3aebf297c59945a75a07','all'),('6f8c89024e8374f9e932050f4757c6fd','reconcile')]:
 p=root()/'reports'/(run+'.json')
 raw=p.read_text()
 assert not p.stat().st_mode&0o077 and not any(k in raw for k in ('owner@','sessionId','PRIVATE KEY','Bearer ','CRYPTO_KEY_VALUE','"arguments"','"result"'))
 r=json.loads(raw)
 g,=r['environments']
 assert r['run']==run and r['status']=='pass' and g['case']==case and not g['gaps'] and not g['releaseCredit']
 assert g['cleanup']=='destroyed' and g['name']=='cloud-'+run and not VirtualMachine(g['name']).path.exists()
 assert all(s['status']=='pass' for s in g['steps']) and g['steps'][-1]['reset']=='complete'
 ops=[s['operation'] for s in g['steps'][-1]['operations']]
 assert all(ops.count(k)==1 for k in ('create','publish','grant','variable','delete'))
 c=g['checks']
 assert tuple(c)==sequence(case) and ops.count('invoke')==len(c)-1 and all(v['status']=='pass' for v in c.values())
 a=c['baseline']
 for i,k in enumerate(sequence(case)[1:],1):
  b=c[k]
  assert b['history']==i and all(b[j] for j in ('firstInvocation','guarded','storage','credentials','variable','manager','settings'))
  assert all(a[j]==b[j] for j in ('application','request','version','revision'))
  assert b['limits']==(a['limits'] if i<=3 else dict(a['limits'],manualUploads='12345678'))
  if 'reconcile' in k: assert b['heads']==2
  if i>1:
   assert b['before']==previous
   compare(previous,b['after'],k)
  previous=b['after']
 print(case,i,'pass')
PY
```

## Residual Risks and Optional Developer Checks

The retained evidence demonstrates a disconnected single-node guest with local authentication and a synthetic control endpoint. It cannot establish public connectivity, hosted authentication, multi-node recovery or release qualification. No optional checks.

## Disposition

clean
