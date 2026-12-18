# 05 — Give scenarios reusable authenticated Cloud operations

## Outcome

Scenario authors can run the same application workflow with distinct users, verify permissions and repeat it without writing authentication, publication or cleanup code for every test.

## Requirements

- Use the verified [local environment](2026-12-18-04-local-cloud-environment.md) or an explicitly designated compatible connected test installation. Keep identity selection separate from Cloud build selection. Never silently switch providers or targets.
- Provide authenticated clients for predefined owner and nonowner identities. Handle token expiry within the selected provider's contract. Keep secrets and bearer tokens out of diagnostics and persisted evidence.
- Support application creation, staging, validation, publication and invocation through supported Cloud interfaces. Expose stable application and publication identity, the invocation result and actionable failure information.
- Scope data to a run and scenario. Reset only owned resources, preserve other users' state and prevent unsafe reuse after failed cleanup.

## Acceptance criteria

- [ ] Two independent local scenarios complete the same authenticated workflow using shared operations with different application data. Each invocation returns the expected result for its own confirmed publication.
- [ ] The owner can perform an authorized operation. The nonowner is denied that operation on the same private resource. Expired or invalid credentials never cause a fallback to a different user or provider.
- [ ] A controlled connected run uses the same operations and selected build identity. Unavailable prerequisites are distinguished from application failures. Failed staging or publication cannot be mistaken for success using an older result.
- [ ] Reset and rerun leave unrelated applications intact, including after partial failure. A failed reset blocks unsafe reuse. Reports preserve operation outcomes and identifiers without disclosing credentials or private payloads.

## Context

Depends on Ticket 04. These operations support [Ticket 06](2026-12-18-06-local-cloud-regressions.md). Real Supabase sign-in and email delivery belong to connected QA. Keep those dependencies optional for local development.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Shared clients must preserve authorization boundaries and isolate persistent application state across failures and retries.
- **Reassessment triggers:** Reassess if existing clients and reset behavior fully cover the requested workflow.
