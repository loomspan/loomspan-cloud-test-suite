# Local Cloud regressions Implementation Plan

## Overview
- Ticket: `ai/thoughts/tickets/2026-12-18-06-local-cloud-regressions.md`
- Research: `ai/thoughts/research/2026-12-18-06-local-cloud-regressions.md`
- Outcome: select repeatable authenticated checks against a pinned build in a new isolated guest, with explicit evidence of serving behavior and teardown.

## Current State

`suite/__main__.py:main` only selects scenarios for fixture runs. `suite/runner.py:run_cloud` launches authenticated without a consumer. `suite/local.py:run_local` owns VM creation, offline imports and cleanup. `suite/authenticated.py:Fixture.followup` binds a short-lived session and control app to stable pods. `suite/scenarios.py:Scenarios.workflow` resets immediately after one invocation. Its latest receipt comparison assumes success. Cloud application_status.go separates latestOperation from lastConfirmation (operation and timestamp only). The historical executor requires host registration. The selected image runs guard-launch.sh followed by java -jar, and the simulated model in tests/test_scenarios.py cannot prove executor use.

## Desired End State

A new local command selects membership, publication, recovery and guarded-network checks. Each application scenario establishes its own prerequisites and resets its own app. Full mode runs network first and disruption last. Existing authenticated, fixture, connected and qualification behavior remains available unchanged.

## Scope
### In scope
- Local selection, deterministic executor and ZIPs, authenticated operations, isolated receiver checks, replacement, sanitized reporting, docs and tests.
### Out of scope
- Changes to sibling projects, publishing, existing clusters, host disks, hosted identity/email, public control or production qualification.

## Active Project Guardrails

None recorded in `ai/thoughts/design-lens.md`.

## Impact and Risk Analysis

An added executor changes the runtime classpath. Attribute the selected image and fixture separately and grant no release credit. Never accept caller-supplied code or destinations. Isolate writes to verified new applications and a single fresh VM. Keep the existing lock, failure propagation and finally cleanup. A failed latest operation must never become the expected current version. Recovery cannot depend on retries that hide wrong successful responses.

## Implementation Approach

Share the existing application lifetime and transport. Add a local-only orchestrator inside the authenticated fixture. Use a minimal suite-owned Java configuration with the same registration pattern as Cloud's MilestoneExecutorConfiguration. Use Spring Boot PropertiesLauncher as in Cloud phase1-acceptance/verify.py, after the selected image checks its own guard. Avoid rebuilding images, importing historical evidence beans or relying on a model.

## Phase 1: Scoped application and publication operations

### Changes
- [x] `suite/scenarios.py` — extract the ownership, exception, save and reset envelope from Scenarios.workflow for reuse. Split _Application.perform into create/privacy, stage, publish/confirm, current and invoke operations. Preserve workflow arguments, Result, single-consumer lock and reset blocking. Accept empty 204 only for expected no-content calls.
- [x] `suite/regressions.py` — implement membership using the local nonowner email, owner PUT Manager, nonowner status 200 for the same app, owner DELETE with encoded email and renewed 404. Use the existing initial privacy check, deletion polling and unrelated owner control.
- [x] `suite/regressions.py` — build stable timestamp ZIPs with app/SKILL.md, loomspan/execution.yaml and loomspan/skills/echo.yaml under the app root. Use a qualified echo-release executor and required text. Publish distinct A then B, require distinct revisions, requests and versions and exact release/input results with sessions. Stage a different unknown executor, check invalid diagnostic and 422 failed publish with matching request lookup. Verify latest failure separately from B's confirmation, exactly one current B and exact B invocation. Retain ordered digest-only publication evidence with outcome labels.
- [x] `tests/test_regressions.py` — scripted transport, malformed replies, rollback detection and cleanup tests.

### Automated verification
- [x] `python3 -m unittest tests.test_regressions tests.test_scenarios -v` — new transitions and legacy workflows pass offline.
### Optional developer checks
- None.

## Phase 2: Guarded executor and replacement

### Changes
- [x] `suite/fixtures/RegressionConfiguration.java` — scanned engine-package configuration registers a public host generation via SkillReloader and a SkillExecutor bean returning release + "/" + text. No network calls or model.
- [x] `suite/regressions.py` — compile only that source with JDK 21, -proc:none and temporary compile dependencies from the read-only sibling execution-engine/target Boot JAR (verify pinned-framework.json wrapper and starter hashes, use safe generated filenames). Package only generated classes. Fail closed on unavailable inputs. Mount a small immutable guest ConfigMap read-only with fixture JAR and executable java wrapper. Use a fixed PATH for this container only. Wrapper requires the exact -jar /app/execution-engine.jar prefix, then execs the image JVM by absolute path with loader.path pointing to the fixture JAR, original engine classpath, PropertiesLauncher and original remaining args. Keep image entrypoint and guard marker enforcement. Record fixture digest and launch mode.
- [x] `suite/local.py` — separate one-time secret/certificate setup in Local.engine_probe from reusable pod creation. Reuse the identical spec, selected image, guard, security context, encrypted claim, readiness and five-second scenario grace. Keep default launches untouched.
- [x] `suite/authenticated.py` — expose replacement only within this active local run. Require the newly created VirtualMachine bound to the report, reverify VM identity/isolation, health and expected launcher UID before deleting only suite-launcher in loomspan-engine. Wait for removal, recreate, verify placement, privileges, marker, mounts and fresh Console connection. Require different UID and instance, same backend/database UIDs and issuer. Update expected identities only after verified transition. Keep normal health strict.
- [x] `suite/regressions.py` — recovery independently runs A/B/rejection then replaces once. Poll status boundedly for restored serving, assert B and failed latest receipt remain, no republish, check first invocation exactly and recheck identity. Save before/after identity evidence.
- [x] `tests/test_regressions.py` — manifest, ownership refusal, identity drift, restore and invocation faults.

### Automated verification
- [x] `python3 -m unittest tests.test_regressions tests.test_authenticated tests.test_local -v` — only authorized transitions succeed, stock manifest preserved.
### Optional developer checks
- None.

## Phase 3: Select, execute and document the local suite

### Changes
- [x] `suite/__main__.py`, `suite/runner.py`, `suite/regressions.py` — add `cloud regressions --config FILE` with exactly one of --scenario, --group or --all. Group applications includes membership and publication. Group isolation includes network and recovery. Reject selectors elsewhere and reject shared/connected config before provisioning. Route through locked run_local with authenticated scenario grace.
- [x] `suite/local.py`, `suite/authenticated.py` — for selected network replace the sandbox stage with Local.qualify(report) using guest_checks.sockets before launches. Keep incident evidence and stop on failure or inconclusive controls. Run selected app cases serially in followup. Load executor only for publication or recovery. Record selection, per-case status, dependency skips, build, application, reset and VM cleanup. Fail incomplete runs. Mark releaseCredit false and separate connected gaps including public control, Supabase and email from local failures.
- [x] `README.md`, `CLOUD.md` — document selectors, prerequisites, disposable behavior, evidence boundaries, fixture changes and recovery semantics.
- [x] `tests/test_regressions.py` — CLI, incident, reporting, repeatability and opt-in guest integration.

### Automated verification
- [x] `python3 -m unittest discover -v` — offline suite passes without provisioning.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_regressions.GuestLive -v` — authorized retained ad6619c candidate, fresh guest, all selected outcomes and cleanup verified. Report any unavailable prerequisite as a gap.

### Optional developer checks
- None.

## Test Strategy

Use scripted requests and VM doubles for fault paths and selection, then inspect actual guest reports for executor output assertions, replacement and cleanup. See companion testing plan.

## Acceptance-Criteria Traceability
| Acceptance criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| Create, invoke, update, reject | application operations and Java fixture | A/B/invalid/B sequence and guest |
| Access and deletion | Manager transition and scoped reset | 404/200/404 and control survival |
| Recovery | verified launcher replacement | UID and instance changes, B first result, shared refusal |
| Protection | guest sockets and stage stop | paired controls, delivery fault, public gap |
| Selection and reporting | local registry and Report | repeated selectors, sanitization and teardown |

## Risks and Rollback/Recovery

On ambiguity stop reuse, retain the sanitized slug and blocked steps, attempt only proven owned reset and destroy the scoped VM even on interruption. Never reuse uncertain state or fall back to connected infrastructure. Rerun in a fresh VM. Removing the new route and fixture wiring restores the existing paths without migrations.

## References
- Ticket and research above, `suite/virtual.py:VirtualMachine.verify`, `suite/guest_checks.py:sockets`, `suite/report.py:Report.finish`.
- Read-only Cloud `platform/internal/cloudbackend/{application_status,application_memberships_rest,publication_recovery}.go`, `execution-engine/src/main/docker/guard-launch.sh` and `platform/deploy/k3s/phase1-acceptance/verify.py`.

## Execution notes

The trusted compile input stays in the sibling checkout. For checkout selections
the fixture build also checks its Framework commit against candidate evidence.
The fixture JAR includes explicit package directories alongside the generated
classes because Spring scans the engine package by URL. A JDK 21 class-loader
probe against the original fixture digest could not locate the engine package.
The same probe located it after adding directory entries. The original guest
passed network, membership and reset, then failed initial staging validation
and destroyed its VM. No application responses are logged for diagnosis.

The original engine Pod manifest is reused for replacement. The VM's creation,
report, external flag, server, isolation, launcher UID and health are checked
before deletion. The fixture compares bound volume names in addition to mount
and encryption checks. Fixed result labels are recorded only after matching the
release, fresh per-invocation text and nonempty session.
