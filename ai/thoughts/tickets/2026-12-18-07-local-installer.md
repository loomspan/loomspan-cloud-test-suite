# 07 — Install working Cloud from scratch in a disposable guest

## Outcome

A developer can prove the packaged Cloud installer produces a working local installation from a clean machine without hosted accounts, existing infrastructure or external test traffic.

## Requirements

- Start from the suite's isolated KVM environment with a selected Cloud build. Provision prerequisites including local PostgreSQL, the lightweight HTTPS test issuer, ingress, certificates, protected node runtime and encrypted storage. Keep the guest independent of any running development instance.
- Use the selected build's real installer and supported operator interfaces for preparation, checks, node verification and initialization. The installer must create the actual Cloud deployment, policies, storage bindings and credentials. Verify the running components and deployed artifacts against the intended inputs.
- Keep the guard, real preflight, admission, authentication and TLS checks active. An isolated deterministic simulation may supply the public control inside the disconnected guest. Identify all fixture inputs and differences from stock artifacts. Never fabricate successful probe results or grant public, hosted or release credit.
- Exercise the existing local regression scenarios against this installation. Preserve existing fixture, qualification and connected workflows. Record stage results, build identity and cleanup without secrets.

## Acceptance criteria

- [ ] One documented local invocation on a clean disposable guest reaches successful Initialize and first start without a site operator or hosted credentials. Real Check and node verification succeed before serving on a protected node. Missing controls block dependent steps.
- [ ] The installed backend and guarded engine are ready and communicating. Verified ingress, certificate trust, application migrations, encrypted shared and history storage, trace-only engine access, recorded bindings and bootstrap credentials agree with the installation.
- [ ] The installer-created environment passes local isolation, membership, publication and replacement recovery checks, including the first invocation after restoration. No separately provisioned substitute deployment supplies the results.
- [ ] A repeat clean run has fresh identities. Reports distinguish local fixtures from real release evidence and name failures and skipped checks. Teardown after success or failure preserves unrelated resources, host configuration and data. Existing workflows remain selectable.

## Context

Build on [Ticket 02](02-2026-12-18-cloud-installer-integration.md) and [Ticket 06](2026-12-18-06-local-cloud-regressions.md). The existing local rehearsal expects a failed public probe. The existing authenticated guest provisions its own workloads. Neither establishes successful installer initialization. Use a checkout candidate now. Keep any necessary test-only additions confined to the isolated fixture and record their provenance. Production changes belong in Cloud.

## Execution profile

- **Recommended:** Full 5-Step Pipeline
- **Confidence:** high
- **Rationale:** The installer owns security, credentials and persistent state across several services.
- **Reassessment triggers:** Reassess if the full workflow already exists with executable coverage and only documentation remains.
