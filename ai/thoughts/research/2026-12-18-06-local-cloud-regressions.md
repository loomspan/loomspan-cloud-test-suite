---
date: 2026-12-18
repository: loomspan-cloud-test-suite
branch: main
commit: 8dc088092289320644f4a6715fd5c8be149d3660
ticket: ai/thoughts/tickets/2026-12-18-06-local-cloud-regressions.md
tags: [local, cloud, extensions, recovery, membership, guard]
---

# Local Cloud regressions research

## Research Question

What does the suite currently exercise against a selected build, and where do Cloud and Framework expose deterministic invocation, membership, publication failure, replacement recovery and network evidence?

## Summary

The authenticated guest already runs the guarded engine and backend with local identities. Its reusable workflow owns a single publication through deletion. The live test supplies a simulated model. Cloud's deterministic Java executor exists in test sources only. The archived scenario describes the desired recovery observation, while Cloud's current placement observer and publication recovery loop implement automatic restoration.

## Repository State

At 2026-12-18T16:23:25-08:00 the suite was clean, five commits ahead of origin/main. The supplied retained candidate 97b317593bfb96d9cce3ac693f3adca8 comes from ../loomspan-cloud commit ad6619c87cf8fd6f864991ac1ee3ab6dcb2ea691. The sibling checkout at fc17d8a99f224536555b6143b949c55a05cbfbd7 has no diff from that commit in execution-engine, platform/internal/cloudbackend or platform/internal/testissuer. Framework evidence uses ../loomspan-framework tag v1.0.0-beta.10 matching Cloud execution-engine/pom.xml:16-26. Research inspected sources only. No guest, cluster or remote service was contacted.

## Current Behavior and Data Flow

### Selection and ownership

- `suite/__main__.py:29-53` separates cloud case/config dispatch from the fixture run command's mutually exclusive scenario, group and all selectors. `suite/runner.py:25-42,134-147` includes a destructive fixture case, while cloud authenticated currently calls run_local without a consumer.
- `suite/local.py:538-580,583-610,642-678` allocates a fresh VirtualMachine per report, checks private release input, amd64 and both offline archives, records release evidence and verifies guest identity. Authenticated stages stop at first nonpass. Unrun stages identify the blocker. Cleanup attempts guest destruction in finally. `suite/virtual.py:38-87` checks the managed Docker guest and its isolation. No existing target enters this path.
- `suite/authenticated.py:16-23,130-191,239-300` provisions local TLS issuer, PostgreSQL and encrypted claims, binds backend, database and engine pod identities and checks the latest Console connection against pod UID and IP. Proof creates and retries an owner sales application and checks nonowner privacy. Followup checks fixture health before and after successful consumer work and invalidates the Session on exit. A changed UID or engine instance currently fails health.
- `suite/scenarios.py:41-91,100-165,191-203` generates a unique slug, verifies the unrelated control application, validates fresh ownership, checks nonowner denial, then stages, validates, publishes, polls the request and verifies exact result and nonempty session ID. It cleans up only a proven new application via 202 Deleting, bounded absence polling and another control read. Ambiguous creation or failed reset blocks reuse. There is no caller-visible interval between confirmed invocation and reset.

### Deterministic extension evidence

Cloud paths below are relative to ../loomspan-cloud. Java files under the engine package are relative to execution-engine/src/{main,test}/java/ai/loomspan/cloud/engine.

- Framework `docs/quickstart-executors.md:96-97,155-168` shows annotated Java methods receiving SkillExecutorInvocation. A search of the pinned Framework main Java tree and Cloud engine production sources found no concrete @SkillExecutor registration for echo. Cloud `ExecutionEngineApplication.java:6` uses Spring Boot scanning. `execution-engine/Dockerfile:5-10` ships the packaged JAR and launch/readiness scripts. `execution-engine/src/main/docker/guard-launch.sh:3-8` verifies the expected revision against the loopback alias before executing java -jar. The image entrypoint has no external classpath argument.
- Cloud `platform/deploy/k3s/phase1-acceptance/verify.py:157-205` copies compiled test classes separately and uses PropertiesLauncher with loader.path. This historical fixture image launches Java directly. It does not exercise the current guarded entrypoint. `fixture/MilestoneExecutorConfiguration.java:29-68,86-109` activates under milestone-fixture, registers a bean and publishes a PUBLIC milestone-host generation with empty execution settings. Its echo-release executor returns skillConfig release, a slash and input text for ordinary text. `platform/internal/cloudbackend/testdata/staging/echo-authored.yaml:1-9` declares the qualified executor, required string input and release config. The fixture configuration also imports evidence beans. This is evidence for host registration, not an executor shipped inside a customer ZIP.
- `tests/test_scenarios.py:326-363,369-421` packages app/SKILL.md, app/loomspan/execution.yaml and a skill under app/loomspan/skills, starts a local Responses fixture and runs two workflows. Its deterministic model reply does not demonstrate executor execution. Cloud `PublicationGenerationTest.java:74-124` separately exercises valid and unknown qualified executors with a test registration and unchanged serving generation.

### Membership, publication and restoration

The following Go paths are relative to Cloud platform/internal/cloudbackend unless otherwise specified.

- `../testissuer/issuer.go:28,93` binds the guest nonowner to nonowner@example.test. `backend.go:54-56`, `application_memberships.go:30-39` and `application_memberships_rest.go:43-83` expose PUT /members with email and role Manager or Caller and DELETE /members with one URL-encoded email query value. Both return empty 204 on success. `application_status.go:87-92` requires Manager permission. `application_memberships_integration_test.go:76-112` exercises role changes and subsequent privacy. The guest client mints tokens per request and forwards methods with a ten-second HTTP timeout (`suite/guestapi/main.go:29,65-106`). `suite/authenticated.py:85-97` returns None for empty responses, while `suite/scenarios.py:100-115` currently requires a dictionary for every accepted status except 404.
- `publication.go:120-148` returns 422 for failed pack or fresh validation. `publication_integration_test.go:575-595` distinguishes a failed 422 receipt visible through request lookup from a later 409 engine rejection and a 503 malformed validation response. `publication_inputs_integration_test.go:266-278,318` covers failed validation with an unknown executor diagnostic and preservation of the current selection.
- `application_status.go:24-77` reads current version, latest operation and last confirmation separately. A failed latest operation can coexist with an earlier confirmed publication. `suite/scenarios.py:168-189` accepts clean validation and pending/success receipts only, compares latestOperation to the confirmed receipt and checks exactly one current /packs version. This comparison assumes no intervening failure.
- `publication_recovery.go:72-103,186-220` plans namespaces on eligible engine session changes, retries unsettled restores and reads the stored current ZIP and variables. `suite/local.py:414-473` creates certificates and a console secret, then a standalone suite-launcher pod with guard runtime, marker, snapshot readiness and persistent traces in authenticated mode. This pod has no replacement controller. The scenario grace override is five seconds. `suite/authenticated.py:70-78,246-272` ties the connection to the original pod and instance. Readiness alone does not establish application restoration.

### Network and report boundaries

`suite/guest_checks.py:52-136` builds an offline Go fixture, verifies the protected pod marker, bounds the receiver to the guest pod CIDR and checks TCP/UDP 8080 and 2049 between successful ordinary controls. A protected connection, echo or receiver match records an incident and raises. Timeout requires complete capture and an uninterrupted receiver. This evidence covers an isolated guarded pod. `suite/local.py:395-399,545-549,623,645-654` separates qualification from the authenticated sandbox stage. `suite/qualification.py:185-228` records connected incidents separately. Public controls, hosted auth and external qualification remain outside the isolated guest. `suite/report.py:13-38` marks errors, pending/failed/retained cleanup, failed resets and failed/unmet/running steps as failure. Skipped steps alone do not fail a report. Authenticated evidence carries releaseCredit false.

## Existing Tests and Fixtures

`tests/test_scenarios.py:79-234` covers private applications, failed responses, polling drift, reset ownership, sanitization and connected selection using doubles. Its opt-in guest exercise requires local Docker/KVM, the selected candidate and the sibling Cloud issuer source built by `suite/authenticated.py:143-159`. No current suite test combines deterministic registered execution, membership changes, rejected publication and replacement. The sibling integration tests establish separate contracts, not a live result for this candidate.

## Historical Context

Commits 469201d, 99e2abb and 8dc0880 added qualification, the authenticated guest and shared operations respectively. `ai/thoughts/plans/2026-12-18-05-authenticated-scenarios.md:27` explicitly used a simulated model because the milestone executor was test-only. `README.md:166-175` preserves failed replacement, update and recovery expectations while identifying old build and probe assumptions as historical.

## Open Questions

The stock guarded engine and the historical class-augmented test launcher are different execution environments. The suite has no existing path combining those properties. The precise fixture attachment, evidence scope and selection interface remain planning decisions.
