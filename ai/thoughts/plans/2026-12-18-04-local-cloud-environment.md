# Local authenticated Cloud implementation plan

## Overview
- Ticket: `ai/thoughts/tickets/2026-12-18-04-local-cloud-environment.md`
- Research: `ai/thoughts/research/2026-12-18-04-local-cloud-environment.md`
- Outcome: Run an authenticated API check and subsequent consumer against one fresh offline guest, then remove it.

## Current State

`suite/__main__.py` locks the CLI and reads `runner.CLOUD`. `suite/runner.py:run_cloud` dispatches local and qualify before connected workflows. `suite/local.py:baseline` and `Local.workloads` verify selection and guest OCI content. `run_local` provisions a journaled VirtualMachine and reports hosted gaps. Its PostgreSQL filesystem, encrypted test claims and short-lived launcher are independent. `suite/qualification.py:qualify` consumes those exact steps. `suite/report.py:Report.finish` permits skips alone. Cloud startup runs migrations, but /readyz alone proves neither issuer trust nor engine communication.

## Desired End State

`python3 -m suite cloud authenticated --config /private/local.json` accepts the same source-only selection. Success requires all local prerequisites, fresh identities and storage, live component checks, API assertions, a follow-up and cleanup. Report local scope explicitly. Existing commands retain their outcomes and public preflight.

## Scope
### In scope
- Suite orchestration, independent trusted issuer build, guest resources, verification, tests and operator documentation.
### Out of scope
- Changes in Cloud, external targets, node promotion, host storage or cluster configuration, hosted identity, publication, general scenario helpers and release qualification.

## Active Project Guardrails
None recorded.

## Impact and Risk Analysis

Only the verified Docker/KVM guest may receive resources. Keep the network disabled, sole device /dev/kvm, private virtual disks and bounded waits. Shared runner edits risk false qualification or accidental connected dispatch. Sensitive stdout, diagnostics and callback exceptions can leak through Error text. Constrain evidence to checked identifiers and fixed outcomes. Preserve the lock and ownership journal through teardown. Do not touch unrelated pending tickets 04–06 or sibling files.

## Implementation Approach

Use a distinct case sharing the guest lifecycle. Adding local successes to rehearsal would conflate mandatory external gaps with local readiness. Follow Cloud's explicit fixture inputs instead of modifying installer checks. Build the issuer alone from trusted sibling source independently of either selected release. Keep HTTP traffic and token handling inside the guest via a small client using kubectl exec for minting and a fixed internal backend address, without redirects or proxy inheritance.

## Phase 1: Guest lifetime and selection
### Changes
- [x] `suite/runner.py` — add authenticated to CLOUD and route before workflow. In `suite/local.py:run_local` share the locked release, capacity, cluster, network, administrator, workload import, certificates, prepare, guard verification, storage and cleanup paths with a separate authenticated step graph. Leave qualification, rehearsal, installer negative checks and external gaps unchanged. Require both offline artifacts and never derive fixture code from selection fields.
- [x] `suite/authenticated.py` — define an authenticated fixture and synchronous consumer boundary. Persist local-only scope and release identity, record first unmet dependency for skips and fail closed on incomplete required steps. Use fixed stage reasons, bounded waits and allowlisted results. Invalidate access in finally before guest destruction even on interruption or report errors. Keep failed cleanup retryable via existing journal.
- [x] `tests/test_authenticated.py` — exercise dispatch, source pins, dependency failure, interruption, consumer and teardown with doubles.
### Automated verification
- [x] `python3 -m unittest tests.test_authenticated tests.test_local -v` verifies isolated routing, blocked consumers and unchanged rehearsal.
### Optional developer checks
- None.

## Phase 2: Start and verify real components
### Changes
- [x] `suite/local.py:Local.volumes` and `Local.database` — extract reusable encrypted storage class and claim verification. Give PostgreSQL dedicated encrypted RWO data with PGDATA subdirectory, preserve verify-full, role and grant checks. Mount encrypted writable data/history for management and encrypted traces for the guarded engine, respecting namespace boundaries and UID 10001. Verify actual mounted PVCs, healthy encrypted Longhorn backing and dm-crypt, avoiding unrelated writer probes. Keep existing modes intact.
- [x] `suite/authenticated.py` — build static Linux testissuer for the guest architecture from `../loomspan-cloud/platform/deploy/k3s/testissuer` using the module toolchain in read-only module mode and private temporary output. Transfer via guest stdin into a shell-equipped private fixture Pod with emptyDir. Initialize fresh state, serve HTTPS at the test-issuer Service FQDN under /auth/v1, verify JWKS and distribute only ca.pem to backend SSL_CERT_FILE. No host fixture state or modified trust store.
- [x] `suite/authenticated.py` and `suite/local.py:Local.engine_probe` — reuse restricted guard setup, revision, DNS, snapshot readiness and certificate logic for a lifetime engine with Cloud's watch label and execution-engine container name. Use selected digest images with Never pulls. Supply management Pod watch RBAC, management client SPIFFE, engine DNS and readiness identities, matching fresh console key, retention identity as required and canonical base64 32-byte variable key. Generate secrets within guest using files. Mount only needed keys. Follow Cloud backend paths, config, public origin, local publishable placeholder, separate DB trust and private Service. No production placement labels or external routes.
- [x] `suite/authenticated.py` — require current ready Pods, migrated database (Goose state and application schema), and backend Engine Console connected after authenticated Probe matching current singleton Pod UID/IP and JVM identity. Reject later disconnects, replacements and stale evidence. Parse diagnostics privately and distinguish migration, trust, timeout and connection failures. Recheck health around handoff.
- [x] `tests/test_authenticated.py` — assert manifest restrictions, storage, trust and readiness failures including stale connections.
### Automated verification
- [x] `python3 -m unittest tests.test_authenticated -v` verifies component contracts and failure classification.
### Optional developer checks
- None.

## Phase 3: Authenticated proof and handoff
### Changes
- [x] `suite/authenticated.py` — privately mint short-lived owner/nonowner tokens on demand. For a valid fixed fixture slug require missing and invalid bearer POSTs to return 401, owner POST 201 then 200 with stable nonempty applicationId and namespace and false then true existing. Require nonowner GET of that application's status to return 404 and owner GET to succeed as the default subsequent consumer. Reject malformed bodies and unexpected status. No arbitrary callback output in reports.
- [x] `tests/test_authenticated.py` — add API matrix and opt-in live guest test with a second independent run. Check fresh public key fingerprints, first-create semantics, cleanup and protected host state.
- [x] `CLOUD.md` and `README.md` — document command, build source/toolchain, capacity, pinned inputs, expected evidence, distinctions from hosted and release workflows, failure diagnostics and scoped destroy retry.
### Automated verification
- [x] `python3 -m unittest discover -v` passes offline.
- [x] `LOOMSPAN_KVM=1 LOOMSPAN_CANDIDATE=97b317593bfb96d9cce3ac693f3adca8 python3 -m unittest tests.test_authenticated.GuestLive -v` proves real guest operation and clean repetition.
### Optional developer checks
- None.

## Test Strategy
Use unittest doubles for controlled published inputs and fault injection. Require real retained checkout execution for cross-service behavior. See companion testing plan.

## Acceptance-Criteria Traceability
| Criterion | Planned code evidence | Planned test evidence |
| --- | --- | --- |
| 1 clean startup | verified images, mounts, schema, issuer and authenticated engine observation | GuestLive, component checks |
| 2 identity and denial | signed create/retry and status matrix | API matrix, GuestLive |
| 3 fail closed and fresh | dependency graph and isolated state | failures and repeated GuestLive |
| 4 usable local success only | gated consumer, dedicated route | dispatch, follow-up and regression suite |
| 5 cleanup and confidentiality | journal, secret confinement, docs | interruption, sentinel and leak checks |

## Risks and Rollback/Recovery
If guest resources are tight, omit unrelated probe workloads and measure actual capacity before changing documented limits. Never relax isolation. On partial cleanup use the recorded environment name and verified destroy path only. Reverting suite changes requires no hosted migration or rollback.

## Implementation decisions

- The Debian guest lacks Python. Build a small static standard-library HTTP client alongside Cloud's actual testissuer. The client invokes guest kubectl for each signed request, accepts only guest Service addresses and disables redirects and proxies. The signing key fingerprint covers the public EC coordinates.
- Give PostgreSQL, management data and engine traces three separate encrypted RWO claims. Management history uses a subdirectory on its own namespace's data claim. Initialize SQLite via the selected backend's explicit `--initialize-history` entry point before normal startup. No cross-namespace trace sharing, publication or storage qualification is asserted.
- Cloud reads its mounted PostgreSQL password byte-for-byte. Remove the generated file's line ending for the backend projection to match the SQL role. Keep issuer CA, database CA and engine credentials separate.
- Stop the authenticated sequence at the first failed stage and name it in dependent skips. The follow-up always verifies owner status and optionally invokes a trusted synchronous callback. Invalidate the session even if the callback raises. Destruction precedes the final report write so an unavailable report directory cannot suppress cleanup.

## References
Ticket and research above, `suite/virtual.py:VirtualMachine`, `tests/test_local.py:GuestLive`, Cloud platform `deploy/k3s/testissuer/README.md`, `deploy/k3s/manifests/`, `internal/cloudbackend/{startup,engine_observation,applications_rest,application_status_rest}.go`.
