# 04 — Run authenticated Cloud locally without hosted services

## Outcome

A developer can start a disposable Cloud backend and execution engine and exercise authenticated APIs without a Supabase project, external test traffic or changes to a running development instance. This gives everyday integration tests a repeatable starting point.

## Requirements

- Extend the [isolated Cloud environment](02-2026-12-18-cloud-installer-integration.md). Use the selected build's real backend, guarded engine, application migrations, local PostgreSQL and encrypted storage. Preserve checkout and pinned artifact selection independently of the dependency choice.
- Use Cloud's small test-only HTTPS issuer with stable owner and nonowner identities, fresh private keys and short-lived signed tokens. Keep normal TLS, signature, identity and authorization checks active. Avoid a separate identity platform, local Supabase stack or changes to production authentication.
- Automate setup, readiness, authenticated API verification and teardown in the disposable guest. Keep fixture trust, credentials and data confined to that run. Allow a compatible scenario to use the verified environment during its lifetime.
- Report local fixture success independently from production installation. Preserve the real installer's public preflight and the [release evidence rules](03-2026-12-18-outbound-network-qualification.md). Never promote a node, reuse a developer database or contact external test endpoints to make local setup pass.

## Acceptance criteria

- [ ] From documented prerequisites and selected artifacts, a clean run starts a migrated database, HTTPS issuer, actual backend and guarded engine without hosted credentials or manual cluster configuration. The backend and engine communicate successfully. The report identifies the build and verified components.
- [ ] A real authenticated owner request creates an application. Repeating it preserves identity. A different user cannot access the owner's private application, and missing or invalid credentials cannot perform the operation.
- [ ] Missing or incompatible artifacts, failed migrations, broken issuer trust or unavailable components prevent a ready result. Dependent actions skip with specific diagnostics. A repeat run cannot inherit stale users' data or keys.
- [ ] A local success is usable by a subsequent check in the same run. It conveys no hosted, installer or network release credit. Existing local rehearsal, qualification and connected workflows retain their distinct outcomes.
- [ ] Success, failure and interrupted cleanup preserve unrelated resources, host configuration and development data. Logs, reports and tracked files contain no credentials, tokens or private keys. Document invocation, prerequisites, expected results and cleanup.

## Context

Depends on Tickets 01–03. Cloud's `platform/deploy/k3s/testissuer/README.md` describes an isolated fixture deployment. The test issuer can be built from trusted Cloud source separately from the application artifacts. No published Cloud version exists yet. Exercise a real checkout candidate and verify published selection with controlled inputs. Support the authorized local WSL2 Docker/KVM environment with private virtual disks and public build dependencies. Hosted sign-in, email, general scenario helpers and full publication workflows are outside this ticket.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** Authentication trust, database migrations and the lifecycle of several real services must work together while remaining isolated.
- **Reassessment triggers:** Reassess if an existing isolated deployment already provides these guarantees and only documentation remains.
