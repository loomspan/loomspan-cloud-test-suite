# Cloud installer integration code review — Cycle 1

## Scope and Repository State

Full 5-Step Pipeline on main at 8223d41. The ahead commit supplies the preceding fixture runner. No staged changes. Reviewed tracked CLI, Docker, lifecycle, runner, ticket and README edits plus untracked Cloud modules, guest files, tests, CLOUD.md, research and plans. Excluded ticket 03. Checked the sibling Cloud installer flags, profile, guard, preflight, storage, workload manifests and application API. Rechecked ownership, credential handling, failure ordering and evidence after fixes.

## Findings

No open findings.

## Findings Resolved in This Context

### [P1] Reject incomplete or incorrectly protected workloads

- Location — `suite/cloud.py:340`, `suite/cloud.py:372`, `suite/cloud.py:383`.
- Scenario and impact — One unrelated Ready certificate, a claim at the wrong mount point or an engine missing its guarded launch command could satisfy attachment. The previous checks used existence, claim names, runtime class and environment only.
- Evidence and fix — Compared Cloud's engine, backend and certificate manifests. Require the named issuer-backed certificates, paths and subpaths, and guard launch and scheduling on both pod and template. Added negative attachment cases and bound profile contents to the identity.

### [P1] Verify published platform image IDs

- Location — `suite/cloud.py:366`.
- Scenario and impact — A valid-looking unrelated SHA256 passed the published path even with a different image running.
- Evidence and fix — Checkout already checked receipt digests. For published images, compare the index or require the trusted site's read-only Linux manifest and config resolution. The new controlled case accepts the platform digest and rejects substitution.

### [P1] Compare the actual maintenance artifacts and rollback revision

- Location — `suite/cloud.py:434`, `suite/rehearsal.py:131`.
- Scenario and impact — Omitting arm64 from an identical amd64 selection satisfied the old upgrade test. A third guard revision on rollback also passed the previous inequality check.
- Evidence and fix — Compare the target bundle before claiming, prevalidate its profile, then require the original revision on rollback. Controlled maintenance tests reproduce both failures and exercise the successful transition.

### [P2] Name missing prerequisites and pass the optional database CA key

- Location — `suite/cloud.py:128`, `suite/cloud.py:196`, `suite/cloud.py:276`, `suite/cloud.py:449`.
- Scenario and impact — Missing certificate APIs or absent operator inputs could produce generic errors or fail after mutation. The documented custom CA was never selected by the installer.
- Evidence and fix — Added named prerequisite checks and passed the configured Secret key using Cloud's installation flag. Tests verify pre-claim failure and the exact installer argument. An additional PTY test checks hidden input and rejection of a negative probe prompt.

## Acceptance-Criteria and Plan Conformance

| Criterion | Code evidence | Test evidence | Result |
| --- | --- | --- | --- |
| 1, 12 provenance and selection | candidate, release, Report | source selection, release binding, retained candidate | Implemented |
| 2, 8 prerequisites and parity | Target.inventory, check, promote | inventory order, missing inputs, control gate | Implemented |
| 3–5 fresh, attach and reuse | workflow, health, Application | composed install, attachment, platform and PTY tests | Implemented |
| 6 fault ordering | rehearsal.fault, audit | preflight failure and fault-recover | Implemented |
| 7 dedicated transitions | lease, interruptions, worker | dedicated transitions, aliased recovery | Implemented |
| 9 protected maintenance | rehearsal.maintenance | maintenance upgrade and rollback | Implemented |
| 10 recovery | backup, recovered | matched and mismatched replacement cases | Implemented |
| 11 reporting | run_cloud, run_local, CLOUD.md | safe evidence and cleanup | Implemented |
| 13–15 disposable local prerequisites, coexistence and traffic boundary | virtual, guest bootstrap, local, profile gate | isolation and prerequisite tests, opt-in GuestLive and InstallerLive | Implemented |

## Active Project Guardrails

None recorded.

## Open Questions and Assumptions

Site observations require a trusted operator and immutable private configuration. The full profile remains appropriate for privileged lifecycle and external integrations.

## Verification Results

- PASS — `python3 -m unittest tests.test_cloud -q` — 15 tests.
- PASS — `python3 -m unittest discover -q` — 49 discovered, 43 passed, 6 opt-in skips.
- PASS — `git diff --check`.
- PASS — `unshare -Urn env LOOMSPAN_LIVE=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_live_cloud -v` — real packaged Prepare, retry, blocked Check and disposal.
- NOT RUN — `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_local.GuestLive -v` — guest lifecycle unchanged by review. No new coexistence evidence in this pass.
- NOT RUN — `python3 -m suite cloud install --config /private/install.json` and the configured matrix in CLOUD.md. No approved external target, credentials, public controls or published release.

## Residual Risks and Optional Developer Checks

Real hosted Auth, successful verification and installation, publication and reuse, maintenance, native platform coverage, audit completeness and replacement recovery remain release blockers. Controlled tests establish suite behavior only.

## Disposition

`fixes-applied`. A fresh independent review is required.
