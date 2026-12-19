# Authenticated scenarios implementation plan

## Overview
- Ticket `ai/thoughts/tickets/2026-12-18-05-authenticated-scenarios.md`
- Research `ai/thoughts/research/2026-12-18-05-authenticated-scenarios.md`
- Give synchronous consumers reusable private Cloud application operations and owned reset within a verified run.

## Current State
`suite/local.py:run_local` pins the release and destroys the guest. `suite/authenticated.py:Fixture.followup` lends a short-lived Session after proving sales access. `suite/guestapi/main.go` mints per role but only sends JSON. `suite/smoke.py:Application` assumes a preconfigured pack and one credential. `suite/cloud.py:Target.health` observes the release and installation. Existing attach is read-only. Only Step 1 research was untracked at planning time.

## Desired End State
The same scenario API runs twice with different content and identities scoped to the application, compares owner and nonowner status, confirms a specific publication and checks its own result. Connected execution requires explicit selection and compatibility. Failures invalidate stale results and always attempt bounded cleanup of owned state. Evidence survives partial failure.

## Scope
### In scope
Library operations, two transport adapters, sanitized report evidence, isolated deterministic model dependency and tests.
### Out of scope
Changes to Cloud, Framework, installer smoke or attach semantics, release credit, real provider onboarding, email and Ticket 06 regression matrix. No external installation or host disk use.

## Active Project Guardrails
None recorded.

## Impact and Risk Analysis
A 200 can indicate existing state, unavailable validation or a previous selection. Invocation lacks a version. A 404 can mean lost access. DELETE is asynchronous. Report.reason preserves Error strings. Enforce exact contracts and fixed failure codes at each boundary. Keep private data out of command arguments, logs, saved fixtures and reports. Keep the selected candidate unchanged throughout.

## Implementation Approach
Use one Python state machine over role-bound request adapters. Keep the existing installer smoke lifecycle independent. The sample milestone executor is test-only. Instead use the production engine's published YAML model configuration with a local Responses fixture. Framework tag v1.0.0-beta.10 matches Cloud execution-engine/pom.xml. Its PublicSkillReloadIntegrationTest.publishesNewModelAliasAndSkillAsOneCandidate and ResponsesFixtures.text show the supported path. Only the model is simulated.

## Phase 1: Shared operations and cleanup
### Changes
- [x] `suite/scenarios.py` introduce a run-scoped Scenarios context with fixed owner/nonowner clients, per-attempt Application and a helper composing create, status, stage, validate, publish, invoke and reset. Accept a pack factory called with the returned namespace, skill, input and expected value. Expose IDs and actual result in memory. Use short slug from run, scenario and fresh nonce, within namespace budget. Never accept a caller's deletion path.
- [x] Require POST applications 201, existing false, matching applicationId and namespace with exact slug and numeric owner prefix. Register ownership immediately before further work. Reject collisions and ambiguous create without adopting or deleting them. Check GET status owner 200 with matching ID and nonowner 404. Keep a positive owner control across cleanup and pin credentials for the session.
- [x] Clear prior success before a new attempt. Stage bounded original ZIP bytes. Require completed valid validation, no blocking issues or missing variables on stage and explicit validate for the identical revision. Publish only that revision with both selection fields. Require publish receipt, bounded GET requests polling for pending, matching request and target, succeeded and confirmedAt. Reject stale, failed, unknown or already_published selection. Check serving, matching latest operation and unique current packs version immediately before and after one invocation. Require session and exact expected string specific to the pack. Never replay uncertain writes.
- [x] Reset in finally, including failures and interruptions. DELETE only registered IDs with same target and owner. Require matching 202 Deleting then poll owner status until absence with positive owner control. Bound time and request counts. Failed or ambiguous cleanup poisons reuse, records unresolved IDs and fails the run even if the original error is caught. Preserve independent failures. Close handles on exit.
- [x] `tests/test_scenarios.py` exercise the state machine against a stateful fake.
### Automated verification
- [x] `python3 -m unittest tests.test_scenarios -v` proves identity, ordering and recovery.
### Optional developer checks
None.

## Phase 2: Verified transports and evidence
### Changes
- [x] `suite/authenticated.py:Session.request` and `suite/guestapi/main.go` add unambiguous base64 ZIP on stdin decoded to application/zip only for staging. Keep original JSON, role mint per call, no redirects, bounded timeouts and session closure. Preserve proof and existing callback behavior.
- [x] `suite/local.py:run_local` and `suite/authenticated.py:Fixture.followup` bind run ID, selected release and evidence sink to session scenarios. Keep health checks, sales control and final destruction. Persist structured steps incrementally, including failed reset. Use fixed operation, role, status, reason, generated app ID and validated or hashed revision/request/version identifiers. Never serialize callback data, exception text, tokens, user data, bodies or session contents. Map unmet setup separately from operation failures and propagate failure to Report.finish.
- [x] `suite/scenarios.py` add explicit connected context for a designated writable test Target with selected release and expected installation identity. Require exclusive allocation, pin including bodyless DELETE and check health against expected identity before mutation and at boundaries. Reject attach, drift and implicit targets. Use verified TLS, fixed host and path, no redirects and private distinct role token files. Pin token contents for the context, require fresh credentials on new entry and fail closed on expiry, replacement or 401. No provider fallback. Accept operator-supplied compatible packs. Test with controlled HTTPS boundary doubles only.
- [x] `tests/test_scenarios.py`, `tests/test_authenticated.py` verify both adapters, reports and lifetime.
### Automated verification
- [x] `python3 -m unittest tests.test_scenarios tests.test_authenticated tests.test_cloud -v` checks parity and existing boundaries.
### Optional developer checks
None.

## Phase 3: Actual invocation on selected images
### Changes
- [x] `tests/test_scenarios.py:GuestLive` and `tests/fixtures/responses.go` provide a bounded guest-only model listener using the existing static Go build and guest transfer pattern. Start from the trusted consumer after VM isolation verification. Guard rules in Cloud platform/internal/engineguard/{profile,rules}.go block private Services and loopback except engine readiness. Use a synthetic global-format IPv4 /32 assigned only inside the disconnected VM to a dummy interface to simulate public egress. Verify local route and bind solely there before use. Never alter guard rules, expose ports, use real external connectivity or send real credentials. Keep this endpoint out of connected packs. Teardown by VM destruction.
- [x] Generate namespace-rooted SKILL.md, loomspan/execution.yaml and loomspan/skills/answer.yaml. Use planning_mode false, named openai connection with inert dummy key and guest base-url ending /v1. Set provider-model to a distinct synthetic label per pack. POST /v1/responses returns the Framework completed output_text envelope derived from the received model label. Invoke through Cloud with empty object input and assert exact label-derived result. Exercise two applications, partial failure and fresh rerun with sales intact.
- [x] `CLOUD.md`, `README.md` document synchronous usage, connected prerequisites, credentials, evidence, limitations, reset recovery and opt-in test.
### Automated verification
- [x] `python3 -m unittest discover -v` offline suite passes.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_scenarios.GuestLive -v` proves real operations and destruction.
### Optional developer checks
None.

## Test Strategy
Use deterministic stateful transport tests, controlled connected adapter tests, then isolated KVM execution. See companion testing plan.

## Acceptance-Criteria Traceability
| Criterion | Code | Evidence |
|---|---|---|
| Two publications | Scenarios and guest transport | GuestLive distinct results |
| Permissions and expiry | role clients | private status, 401 and rotation tests |
| Connected and stale failures | connected context and receipt checks | controlled target and replacement failures |
| Reset and reports | context and report sink | deletion faults, sentinel and redaction tests |

## Risks and Rollback/Recovery
Keep sales as unrelated guest state. Connected use requires stable credentials and exclusive scenario ownership. On ambiguity halt reuse and provide sanitized IDs for designated operator reconciliation. Never sweep by prefix. Preserve VM cleanup records if destruction fails. Rollback by withdrawing scenario consumers and adapters while retaining preexisting proof.

## References
Ticket and research above, Cloud platform/internal/cloudbackend/{applications_rest,staging_rest,publication_store,application_deletion_rest}.go, Framework src/test/java/ai/loomspan/{integration/PublicSkillReloadIntegrationTest,testkit/ResponsesFixtures}.java.

## Implementation observations

- The guest mounts /run noexec. Install the listener under /usr/local/bin, verify its local route using ip JSON and start it with systemd inside the disconnected guest.
- First published invocation returned its expected result but DELETE remained in Deleting beyond 60 seconds. Framework v1.0.0-beta.10 LoomspanProperties.Observability defaults completionGraceTtl to 15 minutes. ScheduledCompletionGraceRetention holds deferred mutations, SkillGenerationManager.priorGenerationsDrained waits for them, and Cloud namespace_drain.go requires that proof. Allow 18 minutes and at most 108 status requests for reset. Opt into a five-second grace with run_local(scenario_grace=True) only for the authenticated guest consumer. This uses the packaged engine configuration and leaves default guests, image selection, guard and connected sites unchanged.
- Connected consumers supply an already claimed writable Target matching the report ID, expected full health identity, distinct private role files and an existing owner control application. The scenario layer does not allocate or destroy connected sites. Each workflow creates a fresh ID and keeps all publication state within that attempt.
