# Cloud installer integration code review — Cycle 5

## Scope and Repository State

Full 5-Step Pipeline. Reviewed the working tree over main 8223d41, the fixture prerequisite ahead of origin/main. No staged changes. Included tracked CLI, Docker, lifecycle, runner, README and ticket changes, untracked Cloud modules, guest build and bootstrap files, configuration guide, tests, research and plans. Excluded ticket 03 and review records. Compared installer, API, profile, workload and storage contracts with the sibling Cloud checkout.

## Findings

### [P1] Validate the trace-only NFS projection

- Location: `suite/cloud.py:445` (health claim loop), `tests/test_cloud.py:324` (PV double).
- Scenario: After successful installation the engine claim binds a static NFS PV. The previous loop read spec.csi for every claim.
- Impact: A supported installation could never clear health to publish or qualify for reuse. The double instead accepted a direct mount of shared storage.
- Evidence: Cloud platform/deploy/k3s/manifests/trace-projection.yaml and bootstrap_storage.go:425–496 define a retained NFS 4.1 export under the shared handle. The focused test failed with exit 1 instead of 0 after modeling that PV.
- Fix: Check both encrypted CSI bindings and compare live claim, volume, share service, subdirectory and projection identities to the complete bootstrap record.

## Findings Resolved in This Context

Implemented the projection check and binding digest. Updated the guide and controlled integration responses. Verified refusal of a changed PV UID, alternate server, full export and CSI substitution before application access. No remaining actionable findings after re-review.

## Acceptance-Criteria and Plan Conformance

| Criterion/decision | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1, 12 source and provenance | candidate, release, runner | source selection, release binding | implemented |
| 2, 8, 15 prerequisites and parity | Target inventory, installer, promotion, local negative control | inventory order, explicit opt-in, diagnostic tests | implemented |
| 3–5 fresh, reuse and attachment | workflow, health, Application | compose, attach, protection drift and projection tests | implemented |
| 6 rejection before mutation | fault, terminal and audit | fault cases, hidden prompt and deployment diagnostics | implemented |
| 7, 9 dedicated lifecycle and rollback | interruptions, worker, maintenance | dedicated transitions and rollback tests | implemented |
| 10 Gate 6 | backup and recovered | replacement, sidecars, credential and trace regressions | implemented |
| 11 evidence | Report, run_cloud, CLOUD.md | canary and cleanup tests | implemented |
| 13–14 local prerequisites and coexistence | local, virtual, guest, Environment | isolation, capacity, cleanup, opt-in GuestLive | implemented |

## Active Project Guardrails

None recorded. Used Ubuntu-native commands, disposable-only boundaries and private diagnostics.

## Open Questions and Assumptions

Configured integration requires a trusted allocator and operator including complete audit observations. The local guest cannot supply independent public HTTPS or designated Supabase.

## Verification Results

- FAIL then PASS — `python3 -m unittest tests.test_cloud.CloudTests.test_trace_projection -v` — reproduced and fixed the PV mismatch.
- PASS — `python3 -m unittest tests.test_cloud tests.test_local -q` — 28 passed, one opt-in skip.
- PASS — `python3 -m unittest discover -q` — 47 passed, six opt-in skips.
- PASS — `git diff --check`
- NOT RUN — `LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live tests.test_live_cloud -v` and `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` — these stop before configured installation health and cannot exercise this change.

## Residual Risks and Optional Developer Checks

Release remains blocked on authorized site evidence for actual install, protection, publication, reuse, failure cases, worker and maintenance transitions, replacement, native architecture matrix and authenticated published baseline. No live external target used. Controlled integration verifies suite decisions only.

## Disposition

fixes-applied
