# Ticket 11 Code Review — Cycle 2

## Scope and Repository State

Full 5-Step Pipeline. Main at 11f5b6b is eleven commits ahead of origin/main through the upgrade ticket. Ticket 11 implementation starts at that clean research baseline. No staged changes. Reviewed the working tree changes to CLOUD.md, README.md, suite/Dockerfile.guest, suite/local_install.py and suite/runner.py and the untracked local_backup and local_recovery modules, recovery tests, research and both plans. Excluded prior audit records. Traced the VM, Docker and journal lifecycle, guest command transport, installer inspection and promotion, scenario sessions, Persistence, polling, CLI and report behavior against the sibling K3s backup procedure.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Consistent source set and fresh protection | Backup.capture checks retention, writers, bindings, key and SQLite inventory across pg_dump and full Longhorn snapshots. Leg.cluster compares scope, server, cluster and node identities. Recover repeats promotion and handler checks. | Quiescence, capture order and coordinator faults plus independent guard results, 90 target files and identical set ID in retained evidence | implemented |
| Application, grant, publication, variable and history continuity | exercise rebinds Persistence to a new scoped session after destruction. Only the source creates or publishes. verify compares stored rows before one fresh invocation. | Recovered application drift and write assertions, retained matching IDs and quotas, history one then two and renewed credentials | implemented |
| Reject unsafe inputs before serving | Backup.gate uses independent source observations. restore checks the dump, exact backup URLs, encrypted detached volumes, variable key and SQLite files before Recover. Normal Initialize expectations remain strict. | All five rejection reasons, gate substitutions, export corruption, import and binding faults and command guard tests | implemented |
| Ownership, privacy and local-only scope | No host backup path. Guest export restricted to Longhorn clients. Coordinator clears transfer references. UID deletion preconditions, owned VM destruction and directory descriptor checks constrain removal. | Interruption, foreign VM, cleanup failure, replaced directories, sentinel and link tests. Both retained groups show destroyed, removed and no release credit. Both journals and work paths absent. | implemented |

## Active Project Guardrails

None recorded in the design lens.

## Open Questions and Assumptions

None.

## Verification Results

- PASS — `python3 -m unittest tests.test_local_recovery -v` (12 including one opt-in skip).
- PASS — `python3 -m unittest tests.test_local_install tests.test_local_maintenance tests.test_scenarios tests.test_environment tests.test_cloud tests.test_runner tests.test_report -v 2>&1 | tail -10` (63 including three skips).
- PASS — `python3 -m unittest discover -v 2>&1 | tail -10` (155 including 22 skips).
- PASS — Tracked and untracked whitespace checks and independent assertions on the private live report (26 source and 24 replacement stages). Exact commands follow.

```sh
git diff --check && git diff --cached --check && python3 - <<'PY'
from subprocess import run
for path in 'suite/local_backup.py suite/local_recovery.py tests/test_local_recovery.py ai/thoughts/research/2026-12-18-11-backup-and-recovery.md ai/thoughts/plans/2026-12-18-11-backup-and-recovery.md ai/thoughts/plans/2026-12-18-11-backup-and-recovery-testing.md'.split():
    r=run(['git','diff','--check','--no-index','/dev/null',path],capture_output=True)
    assert r.returncode==1 and not r.stdout and not r.stderr, r
print('whitespace clean')
PY
python3 - <<'PY'
from pathlib import Path
import json, re
root=Path.home()/'.loomspan-suite'
p=root/'reports/c70b0064aee8e463e9c23566b30a7aa9.json'
r=json.loads(p.read_text())
assert p.stat().st_mode & 0o777 == 0o600
assert not re.search('PRIVATE KEY|Bearer |owner@|sessionId|CRYPTO_KEY_VALUE',p.read_text())
assert r['status']=='pass' and r['transfer']=='memory-released'
for g in r['environments']:
    assert not g['releaseCredit'] and not g['gaps'] and g['cleanup']=='destroyed' and g['work']=='removed'
    assert not (root/(g['name']+'.json')).exists() and not Path(g['directory']).exists()
    assert all(s['status']=='pass' for s in g['steps'])
a,b=[{s['scenario']:s['evidence'] for s in g['steps']} for g in r['environments']]
assert a['cluster']['cluster']!=b['cluster']['cluster'] and a['cluster']['nodes'][0]['uid']!=b['cluster']['nodes'][0]['uid']
assert all(x['verify-nodes']['guarded'] for x in (a,b))
assert a['capture']['set']==b['restore']['set'] and b['restore']['detached']
assert a['capture']['quiesced'] and len(a['reject'])==5
assert all(a['populate'][k]==b['continuity'][k] for k in ('application','request','revision','version','limits'))
assert a['populate']['history']==1 and b['continuity']['history']==2
assert all(b['continuity'][k] for k in ('firstInvocation','manager','variable','healthy','renewed','variableKey'))
print(len(a),len(b),a['capture']['targetFiles'],a['reject'])
PY
```

- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_recovery.GuestLive -v` in this cycle. The retained configured run provides real transfer, restore and continuity evidence. Offline tests separately exercise failure cleanup and replacement of the private directory. No implementation edits in this cycle.

## Residual Risks and Optional Developer Checks

The retained run demonstrates one successful two-guest sequence. It cannot establish timing repeatability or qualify connected services. No optional developer checks.

## Disposition

`clean`
