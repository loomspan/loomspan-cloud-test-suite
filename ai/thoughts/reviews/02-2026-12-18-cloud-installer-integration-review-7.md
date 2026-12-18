# 02 Cloud installer integration Code Review — Cycle 7

## Scope and Repository State

Full 5-Step Pipeline on main at 8223d41. The commit ahead of origin/main implements ticket 01 and supplies the baseline. The index was empty. Reviewed ticket 02's working tree changes and untracked suite modules, guest build files, tests, instructions, research and plans. Excluded unrelated ticket 03 and prior review records. No implementation edits, commits or synchronization.

Traced CLI selection through private reports, isolated build and guest ownership, designated site authority, candidate and platform checks, deployment observations, application requests, rehearsal sequencing and cleanup. Compared the integration boundaries with sibling Cloud ad6619c, including installer flags, profile and probe messages, manifest labels and mounts, bootstrap checkpoints, terminal prompts and backend API responses. Checked subprocess failures and evidence fields for leakage of credentials or raw output.

## Findings

No actionable findings.

## Findings Resolved in This Context

None.

## Acceptance-Criteria and Plan Conformance

The result column covers suite implementation and controlled evidence under the ticket's acceptance rule. Live release evidence remains separate.

| AC and plan decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1. Provenance and private results | candidate.load, Release, Target.inventory, run_cloud | source selection, archive binding and report canaries | Implemented |
| 2. Prerequisites and operation boundaries | Target.inventory, admin, installer and workflow steps | missing dependency and order tests, guest Check | Implemented |
| 3. Attachment | pin, health, attach, read-only publication checks | compatible skip, policy, admission, storage, platform, TLS and publication drift | Implemented |
| 4. Fresh deployment | workflow, health and Application.publish | controlled install and wrong invocation, real guest Prepare, Check and launcher | Implemented |
| 5. Reuse | reuse and reconcile compare identity and reinvoke | composed workflow and stale publication rejection | Implemented |
| 6. Failed preflight | terminal, fault and audit | prompt, wrong node, transient writes, fault recovery and restoration tests | Implemented |
| 7. Dedicated lifecycle | lease claim, interruptions and worker | retry, quarantine, replacement and singleton checks | Implemented |
| 8. Uniform protection | set_profile, promote and shared installer path | both ingress modes, explicit hostname and DNS denial | Implemented |
| 9. Upgrade and rollback | maintenance, policy UID and audited sandbox starts | mixed revision, rollback mismatch, bundle and execution provenance | Implemented |
| 10. Recovery | backup, recovered, paired handles and trace persistence | replacement, sidecars, writer, credential and trace tests | Implemented |
| 11. Diagnostics and guidance | runner, run_local, Report, CLOUD.md and README | persisted steps before release, cleanup failure and interruption | Implemented |
| 12. Source modes | candidate.build and select, release.unpack | real candidate reload, scripted published pins, mixed selectors and substituted archive | Implemented |
| 13. Automatic local prerequisites | Local and VirtualMachine | retained real guest evidence for network, TLS, database, storage, administrator and installer | Implemented |
| 14. Isolation | capacity, Docker constraints, boot.sh, guest.py and scoped destroy | capacity failures, isolation refusal, cleanup retry and retained guest evidence | Implemented |
| 15. Default isolation and opt-in | baseline, offline_preflight and set_profile | forbidden local targets, invalid public controls, exact negative path | Implemented |

## Active Project Guardrails

None recorded in the design lens. Used Ubuntu-native tooling in WSL. No existing cluster or external test target was contacted.

## Open Questions and Assumptions

The designated site must provide the trusted operator, immutable target files, authenticated artifacts and complete audit and backup observations specified in CLOUD.md. The local guest is independent of that operator.

## Verification Results

- PASS — `python3 -m unittest tests.test_cloud tests.test_local -q` ran 29 tests with one opt-in skip.
- PASS — `python3 -m unittest discover -q` ran 53 tests with six opt-in skips.
- PASS — `git diff HEAD --check` found no whitespace errors in tracked changes.
- PASS — The following local check reauthenticated the retained selection, compared a new build-input snapshot with its provenance and checked the guest report against that exact release.

```sh
python3 - <<"PY"
from suite.candidate import *
run="97b317593bfb96d9cce3ac693f3adca8"
with TemporaryDirectory() as d:
 r=select(dict(source="checkout",candidate=run),Path(d))
with TemporaryDirectory() as d:
 s=snapshot(Path("../loomspan-cloud").resolve(),Path(d));assert all(r.evidence["checkout"][k]==v for k,v in s.items())
g,=json.loads((root()/"reports/e4da667f0df5874311c35fe75ccb04bd.json").read_bytes())["environments"]
assert g["cleanup"]=="destroyed" and g["steps"][0]["evidence"]==r.evidence
print([(i["scenario"],i["status"]) for i in g["steps"]])
PY
```

- NOT RUN — `LOOMSPAN_LIVE=1 python3 -m unittest tests.test_live -v`, `LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live_cloud -v` and `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` were not repeated this cycle. No implementation changes required new privileged runs. Existing guest evidence showed 16 passes, two unmet requirements, three blocked steps and successful teardown. This does not independently reestablish current host capacity or fixture coexistence.

## Residual Risks and Optional Developer Checks

Release blockers include designated Auth, public HTTPS and successful verify-nodes, installation with backend and publish/invoke, attachment, stable reconciliation, all three live fault rehearsals, retry, worker and replacement, maintenance and rollback, native architecture and ingress coverage, and Gate 6 recovery. No published release is available. Designated site commands in CLOUD.md were not run because the external targets and inputs are outside authorization. Controlled tests cannot verify site operator behavior or close those gates.

## Disposition

`clean` for ticket implementation. Cloud release qualification remains blocked.
