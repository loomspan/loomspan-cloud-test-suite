# Ticket 11 backup and recovery code review — Cycle 1

## Scope and Repository State

Reviewed main at 11f5b6b, the clean pre-ticket base from research. The eleven earlier local commits belong to preceding work. No staged changes. Reviewed tracked CLI, installer, guest build and documentation changes and untracked recovery modules, tests, research and plans. Traced dependencies through VM isolation, journal destruction, installer guard, health, scenario transport, persistence and reporting. Rechecked the change after fixing cleanup.

## Findings

No open actionable findings.

## Findings Resolved in This Context

### [P1] Pin the original work directory through cleanup
- Location: `suite/local_recovery.py:183-184` before fix, now lines 77–79 and 183–200.
- Scenario: Remove and recreate a work directory before cleanup. The WSL filesystem immediately reused the same inode in a local reproduction.
- Impact: The saved device and inode matched the unrelated replacement. Recursive removal deleted its sentinel, recorded success and allowed the replacement guest to start.
- Evidence: The new recreated case returned zero before the fix. The existing rename test kept the original inode alive and missed this case.
- Fix: Hold a directory descriptor, remove children through its Linux procfs path, recheck the named directory before removing the empty root and close the descriptor on exit. Regression tests check renamed and recreated directories, symlink targets, failed work cleanup and blocked replacement. Also corrected the NFS client description in CLOUD.md.

## Acceptance-Criteria and Plan Conformance

| Criterion or decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| Consistent source, independent guarded target | Leg.cluster and perform compare verified identities, promote independently and recheck protection. Backup.capture drains jobs and writers, inventories SQLite and binds full snapshots and dump to the installation. | Ordered recovery, capture order, quiescence and retained two-guest evidence | Implemented |
| Original application and first invocation | exercise reuses Persistence.verify through a new Session with no replacement create or publish. Checks receipt, exact history, quotas, membership, variable-derived result and fresh session. | Recovered application drift cases and retained history one to two | Implemented |
| Invalid components and credentials | Backup.gate compares original inventory, bytes and passphrase. Restore checks imported files, protected key, sidecars, provenance and detached handles before packaged Recover. | Gate, import, binding, command and credential tests plus five live rejections | Implemented |
| Ownership, privacy and local scope | Verified VM journal, scoped cleanup, bounded in-memory transport, private passphrase files and no release credit. | Interrupted stages, foreign ownership, changed directory, sentinel and report checks | Implemented after fix |

## Active Project Guardrails

None recorded in design-lens.md.

## Open Questions and Assumptions

None.

## Verification Results

- FAIL before fix — `python3 -m unittest tests.test_local_recovery.Recovery.test_ordered_recovery -v` returned 0 instead of 1 for recreated.
- PASS after fix — `python3 -m unittest tests.test_local_recovery -v` ran 12 with one opt-in skip.
- PASS — `python3 -m unittest tests.test_local_install tests.test_local_maintenance tests.test_scenarios tests.test_environment tests.test_cloud tests.test_runner tests.test_report -v` ran 63 with three skips.
- PASS after fix — `python3 -m unittest discover -v 2>&1 | tail -8` reported OK for 155 with 22 opt-in skips.
- PASS — `git diff --check HEAD && git ls-files --others --exclude-standard -z | xargs -0 -n1 git diff --no-index --check /dev/null`.
- PASS — Revalidated private retained report and absence of journals and work paths using the following command.

```sh
python3 - <<'PY'
import json, re
from pathlib import Path
from suite.local_recovery import LEGS
from suite.virtual import VirtualMachine
p=Path.home()/'.loomspan-suite/reports/c70b0064aee8e463e9c23566b30a7aa9.json'
d=json.loads(p.read_bytes())
assert d['status']=='pass' and d['transfer']=='memory-released' and p.stat().st_mode&0o777==0o600
assert not re.search(r'PRIVATE KEY|Bearer |owner@|sessionId|CRYPTO_KEY_VALUE',p.read_text())
a,b=d['environments']
for g in (a,b):
 assert g['cleanup']=='destroyed' and g['work']=='removed' and not g['releaseCredit'] and not g['gaps']
 assert not VirtualMachine(g['name']).path.exists() and not Path(g['directory']).exists()
 assert tuple(s['scenario'] for s in g['steps'] if s['status']=='pass')==LEGS[g['role']]
a,b=[{s['scenario']:s['evidence'] for s in g['steps']} for g in (a,b)]
assert a['cluster']['cluster']!=b['cluster']['cluster'] and a['cluster']['nodes'][0]['uid']!=b['cluster']['nodes'][0]['uid']
assert a['verify-nodes']['guarded'] and b['verify-nodes']['guarded']
assert a['capture']['installation']==a['installed']['installation']
assert a['capture']['set']==b['restore']['set'] and b['restore']['detached'] and len(a['reject'])==5
assert a['capture']['candidate']=='97b317593bfb96d9cce3ac693f3adca8'
assert all(a['populate'][k]==b['continuity'][k] for k in ('application','revision','request','version','limits'))
assert a['populate']['history']==1 and b['continuity']['history']==2
assert all(b['continuity'][k] for k in ('firstInvocation','manager','variable','healthy','renewed','variableKey'))
print('retained evidence verified')
PY
```

## Residual Risks and Optional Developer Checks

NOT RUN in review — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local_recovery.GuestLive -v`. The retained live run establishes guest behavior. The review change affects host directory disposal only, tested on real WSL directories with mocked VM lifecycle. The full two-guest run predates that cleanup change. No release qualification credit.

## Disposition

`fixes-applied` — fresh review required.
